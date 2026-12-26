"""Persistent control panel preferences."""
import json
import math
import sys
from pathlib import Path
from app_paths import user_data_dir
from flight_calls import FLIGHT_TOGGLES

WARNINGS = {
    "SH_LOW": "Shields low", "SH_CRIT": "Shields critical", "SH_DOWN": "Shields down",
    "MISSILE": "Incoming missile", "LOCK": "Radar lock",
    "PULL": "Pull up", "RED": "Collision", "SINK": "Sink rate",
    "YELLOW": "Proximity", "ALTITUDE": "Altitude callouts",
    "FUEL": "Low fuel", "FLARES": "Flares", "NOISE": "Noise decoys",
    **FLIGHT_TOGGLES,
}
VOLUMES = {"master": 0.60, "voice": 0.30, "warning": 0.30, "radar": 0.30}
SETTINGS_PATH = Path(sys.executable if getattr(sys, "frozen", False) else __file__).with_name("settings.json")
# Respect portable installations. New installs share preferences across upgrades.
if getattr(sys, "frozen", False) and not SETTINGS_PATH.is_file():
    SETTINGS_PATH = user_data_dir() / "settings.json"
DEFAULT_BINDING = {"scan_code": 9, "keypad": False, "label": "8"}


def binding_id(kind, value):
    """Compare physical inputs independently of the display label."""
    if kind == "keybind":
        return value["scan_code"], value["keypad"]
    return value["guid"], value["name"], value["slot"], value["button"]


def valid_binding(kind, value):
    if not isinstance(value, dict):
        return False
    if kind == "keybind":
        return (type(value.get("scan_code")) is int and value["scan_code"] != 0
                and type(value.get("keypad")) is bool
                and isinstance(value.get("label"), str) and bool(value["label"].strip()))
    return (isinstance(value.get("guid"), str) and bool(value["guid"])
            and isinstance(value.get("name"), str) and bool(value["name"])
            and type(value.get("slot")) is int and value["slot"] >= 0
            and type(value.get("button")) is int and value["button"] >= 0)


def bindings(settings, action):
    # Keep the original top-level Master ACK fields for older installations.
    return settings if action == "ACK" else settings["warning_bindings"][action]


def routes(settings, kind):
    return {binding_id(kind, value): action for action in ("ACK", *WARNINGS)
            if (value := bindings(settings, action)[kind]) is not None}


def assign(settings, action, kind, value):
    """Return the existing owner on conflict without changing either mapping."""
    if value is not None:
        owner = routes(settings, kind).get(binding_id(kind, value))
        if owner and owner != action:
            return owner
    bindings(settings, action)[kind] = value
    return None


def mixer_levels(settings):
    levels = settings["volumes"].copy()
    for key, enabled in settings["channels"].items():
        if not enabled:
            levels[key] = 0.0
    return levels


def load_settings(path=SETTINGS_PATH):
    settings = {
        "enabled": True, "auto_telemetry": False, "keybind": DEFAULT_BINDING.copy(),
        "voice_pack": "Vesper",
        "warning_bindings": {key: dict(keybind=None, controller=None) for key in WARNINGS},
        "controller": None, "channels": dict(voice=True, warning=True, radar=True),
        "warnings": {key: key not in {"SINK", "ALTITUDE", "FUEL"} for key in WARNINGS}, "volumes": VOLUMES.copy(),
    }
    try:
        saved = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return settings, ""
    except (ValueError, OSError) as error:
        return settings, f"Could not load settings: {error}"
    if not isinstance(saved, dict):
        return settings, "Settings must contain a JSON object."
    if type(saved.get("enabled")) is bool:
        settings["enabled"] = saved["enabled"]
    if type(saved.get("auto_telemetry")) is bool:
        settings["auto_telemetry"] = saved["auto_telemetry"]
    pack = saved.get("voice_pack")
    if isinstance(pack, str) and pack.strip() and all(c.isprintable() for c in pack):
        settings["voice_pack"] = pack
    saved_bindings = saved.get("warning_bindings")
    for kind in ("keybind", "controller"):
        if valid_binding(kind, saved.get(kind)):
            settings[kind] = saved[kind]
        if isinstance(saved_bindings, dict):
            for action in WARNINGS:
                row = saved_bindings.get(action)
                if isinstance(row, dict) and valid_binding(kind, row.get(kind)):
                    assign(settings, action, kind, row[kind])
    channels = saved.get("channels")
    if isinstance(channels, dict):
        for key in settings["channels"]:
            if type(channels.get(key)) is bool:
                settings["channels"][key] = channels[key]
    warnings = saved.get("warnings")
    if isinstance(warnings, dict):
        for key in WARNINGS:
            if type(warnings.get(key)) is bool:
                settings["warnings"][key] = warnings[key]
    volumes = saved.get("volumes")
    if isinstance(volumes, dict):
        for key in VOLUMES:
            value = volumes.get(key)
            if type(value) in (float, int) and 0 <= value <= 1 and math.isfinite(value):
                settings["volumes"][key] = float(value)
    return settings, ""


def save_settings(settings, path=SETTINGS_PATH):
    path.parent.mkdir(parents=True, exist_ok=True)
    temporary = path.with_suffix(".tmp")
    temporary.write_text(json.dumps(settings, indent=2) + "\n", encoding="utf-8")
    temporary.replace(path)

