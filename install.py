"""Install the plugin and its private Python environment for the current Windows user."""

import json
import os
import platform
import shutil
import subprocess
import sys
import venv
from pathlib import Path

ROOT = Path(__file__).resolve().parent
PLUGIN = "com.streamdeckdreo.fan.sdPlugin"
FILES = (
    "manifest.json",
    "main.js",
    "editor.html",
    "control.py",
    "session.py",
    "setup.py",
    "fan.png",
    "fan@2x.png",
)


def prepare(base):
    runtime = base / "venv"
    venv.create(runtime, with_pip=True)
    python = runtime / "Scripts" / "python.exe"
    subprocess.run(
        [
            python,
            "-I",
            "-m",
            "pip",
            "install",
            "--disable-pip-version-check",
            "--require-hashes",
            "--only-binary=:all:",
            "-r",
            ROOT / "requirements.txt",
        ],
        check=True,
    )
    subprocess.run(
        [python, "-I", "-c", "import tkinter, pydreo.client, pydreo.helpers"],
        check=True,
    )
    return python


def deploy(plugins, python):
    dest = plugins / PLUGIN
    if dest.exists():
        existing = json.loads((dest / "manifest.json").read_bytes())
        if existing.get("UUID") != PLUGIN.removesuffix(".sdPlugin"):
            raise SystemExit("Unexpected destination. Nothing was replaced.")
    dest.mkdir(parents=True, exist_ok=True)
    for file in FILES:
        shutil.copyfile(ROOT / PLUGIN / file, dest / file)
    subprocess.run(
        [python, "-E", "-s", "-B", dest / "control.py", "describe"],
        check=True,
        stdout=subprocess.DEVNULL,
    )


def main():
    if (
        sys.platform != "win32"
        or platform.machine().upper() not in ("AMD64", "X86_64")
        or sys.maxsize < 2**32
        or sys.version_info < (3, 11)
    ):
        raise SystemExit("Use 64-bit Python 3.11 or later on Windows x64.")
    plugins = Path(os.environ["APPDATA"]) / "Elgato" / "StreamDeck" / "Plugins"
    if not plugins.is_dir():
        raise SystemExit("Open Stream Deck once, then quit it before installing.")
    running = subprocess.run(
        ["tasklist.exe", "/FI", "IMAGENAME eq StreamDeck.exe"],
        capture_output=True,
        check=True,
    )
    if b"streamdeck.exe" in running.stdout.lower():
        raise SystemExit(
            "Quit Stream Deck from the system tray and run the installer again."
        )
    python = prepare(Path(os.environ["LOCALAPPDATA"]) / "StreamDeckDreo")
    deploy(plugins, python)
    print("Installed. Start Stream Deck and add Dreo Fan > Custom Control.")


if __name__ == "__main__":
    main()
