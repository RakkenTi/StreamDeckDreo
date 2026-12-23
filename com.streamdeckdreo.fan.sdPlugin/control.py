"""Discover model capabilities, validate key settings and run fan commands."""

import json
import re
import sys

import session
from pydreo.helpers import Helpers


def editor(device, state):
    cfg = device.get("config") or {}
    f = cfg.get("fan_entity_config") or {}
    rgb = cfg.get("rgbLight_entity_config") or {}
    rows = {}

    def add(
        k, title, section, choices=None, limits=None, step=1, group=None, axis=None
    ):
        rows[k] = {
            "title": title,
            "section": section,
            "choices": choices,
            "limits": limits,
            "step": step,
            "group": group,
            "axis": axis,
        }

    switches = ["On", "Off", "Toggle"]
    add("power_switch", "Power", "Airflow", switches)
    add("speed", "Speed", "Airflow", limits=f.get("speed_range") or [1, 9])
    add("mode", "Mode", "Airflow", f.get("preset_modes") or [])
    selectors = {
        s.get("directive_name"): s.get("options")
        for sel in cfg.get("select_entity_config", [])
        if (s := sel.get("selector_mappings"))
    }
    if "oscmode" in state or "oscmode" in selectors:
        add("oscmode", "Oscillation", "Direction", selectors.get("oscmode") or [])
    elif "oscillate" in state:
        add("oscillate", "Oscillation", "Direction", switches)
    fixed = f.get("fixed_angle") or {}
    sweep = f.get("oscrange") or {}
    for axis, name in zip("HV", ["horizontal", "vertical"]):
        spec = fixed.get(name) or {}
        group = (
            spec.get("directive_name")
            if fixed.get("mode") == "single"
            else fixed.get("directive_name")
        )
        group = group or (
            axis.lower() + "fixedangle"
            if axis.lower() + "fixedangle" in state
            else "fixed_angle"
        )
        if spec or group in state:
            add(
                axis,
                name.title() + " °",
                "Direction",
                limits=spec.get("range") or [-120, 120],
                step=spec.get("step") or 1,
                group=group,
                axis=axis,
            )
    for axis, name in zip("LRDU", ["left", "right", "down", "up"]):
        dim = "horizontal" if axis in "LR" else "vertical"
        side = sweep.get(dim) or {}
        if not isinstance(side, dict):
            side = {}
        spec = side.get(name) or sweep.get(name) or {}
        group = (
            side.get("directive_name")
            or sweep.get("directive_name")
            or (dim[0] + "oscrange" if dim[0] + "oscrange" in state else "oscrange")
        )
        if spec or group in state:
            add(
                axis,
                name.title() + " °",
                "Swing limits",
                limits=spec.get("range") or [-120, 120],
                step=spec.get("step") or 1,
                group=group,
                axis=axis,
            )
    if rgb or "ambient_switch" in state:
        add("ambient_switch", "Light", "Lighting", switches)
    if "atmcolor" in state or rgb:
        add("atmcolor", "Color", "Lighting")
    if rgb.get("rgb_brightness") or "atmbri" in state:
        add(
            "atmbri",
            "Brightness",
            "Lighting",
            limits=rgb.get("rgb_brightness") or [1, 100],
        )
    if rgb.get("light_modes") or "atmmode" in state:
        add("atmmode", "Effect", "Lighting", rgb.get("light_modes") or [])
    for k, opts in selectors.items():
        if k and k not in rows and opts:
            add(k, k.replace("_", " ").title(), "More", opts)
    for item in (cfg.get("toggle_entity_config") or {}).values():
        k = item.get("field")
        if k and k not in rows:
            add(
                k,
                item.get("labelName") or k.replace("_", " ").title(),
                "More",
                switches,
            )
    return {
        "rows": rows,
        "model": device.get("model", "Dreo"),
        "spacing": [sweep.get(n + "_spacing") or 1 for n in ("horizontal", "vertical")],
    }


def preview():
    return editor(
        {
            "model": "Preview",
            "config": {
                "fan_entity_config": {
                    "preset_modes": ["Normal", "Auto", "Sleep", "Natural"]
                }
            },
        },
        {
            "oscmode": "",
            "fixed_angle": {},
            "oscrange": {},
            "ambient_switch": True,
            "atmcolor": 0,
            "atmbri": 1,
        },
    )


def value(row, k, x, state):
    if row["limits"]:
        lo, hi = map(int, row["limits"][:2])
        if k == "speed" and x in ["+1", "-1"]:
            return min(hi, max(lo, int(state[k]) + int(x)))
        n = int(str(x))
        if not lo <= n <= hi or (n - lo) % int(row["step"]):
            raise ValueError()
        return n
    if k == "atmcolor":
        if not re.fullmatch("#[0-9a-fA-F]{6}", x):
            raise ValueError()
        return int(x[1:], 16)
    options = row["choices"]
    if options == ["On", "Off", "Toggle"]:
        if x == "Toggle":
            return not state[k]
        return {"On": True, "Off": False}[x]
    if options:
        return next(o for o in options if str(o) == str(x))
    if not isinstance(x, str) or not 0 < len(x) <= 64:
        raise ValueError()
    return x


def plan(info, inputs, state):
    rows = info["rows"]
    if not isinstance(inputs, dict) or not inputs or set(inputs) - set(rows):
        raise ValueError()
    cmd = {}
    for k, row in rows.items():
        if k not in inputs:
            continue
        x = value(row, k, inputs[k], state)
        if row["group"]:
            g = row["group"]
            if g not in cmd:
                current = state.get(g) or {}
                cmd[g] = {
                    a: int(current[a])
                    for a, r in rows.items()
                    if r["group"] == g and a not in inputs
                }
            cmd[g][k] = x
        else:
            cmd[k] = x
    for i, (a, b) in enumerate(["LR", "DU"]):
        if a in inputs or b in inputs:

            def get(k):
                group = rows[k]["group"]
                return cmd.get(group, state.get(group, {}))[k]

            if int(get(b)) - int(get(a)) < int(info["spacing"][i]):
                raise ValueError()
    return cmd


def snapshot(info, state, direction=False):
    swing = state.get("oscmode", "fixed")
    axes = {"fixed": "HV", "vertical": "HDU", "horizontal": "VLR", "both": "LRDU"}[
        swing
    ]
    saved = {}
    for k, r in info["rows"].items():
        if r["group"]:
            if (
                k in axes
                and isinstance(state.get(r["group"]), dict)
                and k in state[r["group"]]
            ):
                saved[k] = str(int(state[r["group"]][k]))
            continue
        if direction and k not in ("oscmode", "oscillate"):
            continue
        if (
            k in ("childlock_switch", "mute_switch", "led_switch")
            or k not in state
            or state[k] is None
        ):
            continue
        x = state[k]
        if k == "atmcolor":
            saved[k] = f"#{int(x):06x}"
        elif r["choices"] == ["On", "Off", "Toggle"]:
            saved[k] = "On" if x else "Off"
        else:
            saved[k] = str(x)
    plan(info, saved, state)
    return saved


def sequence(cmd, state):
    cmd = cmd.copy()
    mode = cmd.pop("oscmode", None)
    angles = cmd.pop("fixed_angle", None)
    limits = cmd.pop("oscrange", None)
    power = cmd.pop("power_switch", None)
    if power is True and not state.get("power_switch"):
        yield {"power_switch": True}
    if cmd:
        yield cmd
    if angles:
        if "oscmode" in state and state["oscmode"] != "fixed":
            yield {"oscmode": "fixed"}
        yield {"fixed_angle": angles}
    if mode and not (angles and mode == "fixed"):
        yield {"oscmode": mode}
    if limits:
        yield {"oscrange": limits}
    if power is False:
        yield {"power_switch": False}


def main(action):
    data = session.read(session.account) if session.account.exists() else {}
    info = data.get("editor")
    if action == "describe":
        print(json.dumps({"linked": bool(info), "info": info or preview()}))
        return
    if not info:
        raise ValueError("Connect a fan first")
    t = data["token"]
    ep = Helpers.parse_token_and_get_endpoint(t)
    sn = data["sn"]
    state = Helpers.status(ep, t, sn)
    if state.get("connected") is False:
        raise ValueError()
    if action in ("snapshot", "direction"):
        print(json.dumps({"captured": snapshot(info, state, action == "direction")}))
        return
    if action == "position":
        pos = {
            k: state[r["group"]][k]
            for k, r in info["rows"].items()
            if k in ("H", "V")
            and isinstance(state.get(r["group"]), dict)
            and k in state[r["group"]]
        }
        if not pos:
            raise ValueError()
        print(json.dumps({"pos": pos}))
        return
    if action != "apply":
        raise ValueError()
    cmd = plan(info, json.loads(sys.stdin.buffer.read()), state)
    for step in sequence(cmd, state):
        Helpers.update(ep, t, sn, **step)


if __name__ == "__main__":
    try:
        main(sys.argv[1])
    except Exception:  # noqa: BLE001 - keep cloud responses out of Stream Deck logs.
        sys.exit(1)
