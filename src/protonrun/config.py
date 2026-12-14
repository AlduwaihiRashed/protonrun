"""The user's manual spec corrections."""
import json
import os

PATH = os.path.join(os.environ.get("XDG_CONFIG_HOME") or os.path.expanduser("~/.config"),
                    "protonrun", "config.json")
FIELDS = ("gpu", "cpu", "ram_gb", "vram_gb", "screen")


def load():
    try:
        with open(PATH) as f:
            data = json.load(f)
        return {k: str(v) for k, v in data.items() if k in FIELDS and v}
    except (OSError, ValueError, AttributeError):
        return {}


def save(fixes):
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        with open(PATH, "w") as f:
            json.dump(fixes, f, indent=2)
        return True
    except OSError:
        return False


def load_goal():
    try:
        with open(os.path.join(os.path.dirname(PATH), "goal")) as f:
            goal = f.read().strip()
    except OSError:
        goal = ""
    return goal if goal == "quality" else "performance"


def save_goal(goal):
    try:
        os.makedirs(os.path.dirname(PATH), exist_ok=True)
        with open(os.path.join(os.path.dirname(PATH), "goal"), "w") as f:
            f.write(goal)
    except OSError:
        pass  # still applies to this session


def apply(specs, fixes):
    out = dict(specs)
    for k, v in fixes.items():
        if k in ("ram_gb", "vram_gb"):
            try:
                out[k] = float(v.lower().replace("gb", "").strip())
            except ValueError:
                pass
        else:
            out[k] = v
            if k == "gpu":
                out["gpu_is_manual"] = True
    return out
