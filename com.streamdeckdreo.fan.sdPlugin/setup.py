import hashlib
import queue
import threading
import tkinter as tk
from tkinter import ttk

from control import editor
from pydreo.client import DreoClient
from pydreo.exceptions import (
    DreoBusinessException,
    DreoException,
    DreoFlowControlException,
)
from session import account, save

root = tk.Tk()
root.title("Dreo Fan  /  Connect account")
root.configure(bg="#112331")
body = tk.Frame(root, bg="#112331", padx=28, pady=22)
body.pack()


def label(text, size=11, color="#e9f4fb"):
    t = tk.Label(
        body,
        text=text,
        fg=color,
        bg="#112331",
        font=("Segoe UI", size),
        justify="left",
        wraplength=480,
        anchor="w",
    )
    t.pack(fill="x", pady=4)
    return t


label("Connect your fan", 22)
label(
    "Sign in with your Dreo app account. Only the session token and fan settings are saved, encrypted by Windows.",
    10,
)
email = ttk.Entry(body, width=58)
password = ttk.Entry(body, show="*")
for title, field in [("Email", email), ("Password", password)]:
    label(title, 10)
    field.pack(fill="x", ipady=4)
events = queue.Queue()
buttons = []


def failure(exc, stage):
    if isinstance(exc, DreoFlowControlException):
        return "Dreo is limiting requests. Wait a few minutes before trying again."
    if isinstance(exc, DreoBusinessException):
        if stage == "Sign-in":
            if any(
                x in str(exc).lower() for x in ("password", "credentials", "username")
            ):
                return "Dreo rejected the email or password. Check the email used in the Dreo app."
            return "Dreo declined sign-in. Check your account in the Dreo app."
        return stage + " failed. Dreo declined the request. Try signing in again."
    if isinstance(exc, DreoException):
        if "timed out" in str(exc):
            return stage + " timed out. Try again."
        if "connection error" in str(exc).lower():
            return stage + " failed. Could not connect to Dreo over HTTPS."
        return stage + " failed. Dreo returned an unexpected response."
    return stage + " failed (" + type(exc).__name__ + ")."


def task(fn, success, stage="Fan status"):
    for b in buttons:
        b.configure(state="disabled")
    status.configure(text=stage + "…")

    def worker():
        try:
            events.put((True, fn()))
        except Exception as exc:  # noqa: BLE001 - only display sanitized errors from the worker.
            events.put((False, failure(exc, stage)))

    def poll():
        if events.empty():
            root.after(100, poll)
            return
        ok, value = events.get()
        for b in buttons:
            b.configure(state="normal")
        if ok:
            try:
                success(value)
            except (
                ValueError,
                KeyError,
                TypeError,
                AttributeError,
                OSError,
                IndexError,
            ):
                status.configure(
                    text="Could not read fan settings. Check the selected model."
                )
        else:
            status.configure(text=value)

    threading.Thread(target=worker, daemon=True).start()
    poll()


def button(title, fn):
    b = ttk.Button(body, text=title, command=fn)
    b.pack(fill="x", ipady=4, pady=5)
    buttons.append(b)


def login():
    global client
    if not email.get().strip() or not password.get():
        status.configure(text="Enter your Dreo email and password.")
        return
    # Dreo's Open API expects the same UTF-8 digest as its official integration.
    digest = hashlib.md5(
        password.get().encode("utf-8"), usedforsecurity=False
    ).hexdigest()
    client = DreoClient(email.get().strip(), digest)
    password.delete(0, "end")

    def load():
        try:
            client.login()
        finally:
            client.password = None

    def found(items):
        global devices
        devices = [
            d
            for d in items
            if "fan" in str(d.get("deviceType")).lower()
            or d.get("config", {}).get("fan_entity_config")
        ]
        pick["values"] = [
            f"{d.get('deviceName') or d.get('name') or 'Fan'}   {d.get('model', '')}   • {d['deviceSn'][-4:]}"
            for d in devices
        ]
        if devices:
            pick.current(0)
        status.configure(
            text="Choose your fan and connect."
            if devices
            else "No compatible fan found on this account."
        )

    pick.set("")
    pick["values"] = []
    task(load, lambda _: task(client.get_devices, found, "Device list"), "Sign-in")


def connect():
    if pick.current() < 0:
        status.configure(text="Sign in and select a fan first.")
        return
    d = devices[pick.current()]

    def linked(state):
        if not isinstance(state, dict) or state.get("connected") is False:
            status.configure(text="Fan offline. Check power and try again.")
            return
        active = {
            "sn": d["deviceSn"],
            "token": client.access_token,
            "editor": editor(d, state),
        }
        save(account, active)
        report()

    task(lambda: client.get_status(d["deviceSn"]), linked)


def report():
    status.configure(
        text="Connected. In Stream Deck, drag Dreo Fan → Custom Control onto a key. Click Refresh if the editor is already open."
    )


button("Sign in", login)
pick = ttk.Combobox(body, state="readonly")
pick.pack(fill="x", pady=5)
button("Connect selected fan", connect)
status = label("Connect once to configure any key in Stream Deck.", 10, "#78e8d2")


def disconnect():
    global client, devices
    account.unlink(missing_ok=True)
    client = None
    devices = []
    pick.set("")
    pick["values"] = []
    email.delete(0, "end")
    password.delete(0, "end")
    status.configure(text="Local session removed. Refresh the Stream Deck editor.")


button("Forget this connection", disconnect)
if account.exists():
    status.configure(
        text="A session is saved. Sign in again to replace it or select a different fan."
    )
root.mainloop()
