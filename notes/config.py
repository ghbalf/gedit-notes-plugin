"""Plugin configuration. JSON file, no gi imports."""
import json
import os

_DIR = os.path.expanduser("~/.config/gedit-notes")
_PATH = os.path.join(_DIR, "config.json")
_DEFAULTS = {
    "vault_path": "",
    "daily_note_path_format": "Daily/%Y-%m-%d.md",
    "new_note_location": "vault_root",
}


def load():
    cfg = dict(_DEFAULTS)
    try:
        with open(_PATH, "r", encoding="utf-8") as f:
            data = json.load(f)
        if isinstance(data, dict):
            cfg.update(data)
    except (FileNotFoundError, ValueError, OSError):
        pass
    return cfg


def save(cfg):
    os.makedirs(_DIR, exist_ok=True)
    with open(_PATH, "w", encoding="utf-8") as f:
        json.dump(cfg, f, indent=2)
