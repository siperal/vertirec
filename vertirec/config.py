# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""Persistent settings stored in ~/.config/vertirec/config.json."""

import json
import os
from pathlib import Path

from gi.repository import GLib

CONFIG_DIR = Path(GLib.get_user_config_dir()) / "vertirec"
CONFIG_FILE = CONFIG_DIR / "config.json"

# Instagram Reels output format: 9:16, 1080x1920.
OUTPUT_WIDTH = 1080
OUTPUT_HEIGHT = 1920

# (seconds, label). Instagram has raised the Reels limit several times:
# 90 s -> 3 min (Jan 2025) -> 20 min for uploads. 3 min is the default
# because longer Reels may be shown less often to non-followers.
TIME_LIMITS = [
    (90, "90 seconds (classic Reel)"),
    (180, "3 minutes (Reel)"),
    (1200, "20 minutes (upload maximum)"),
]
DEFAULT_LIMIT = 180


def _default_output_dir():
    videos = GLib.get_user_special_dir(GLib.UserDirectory.DIRECTORY_VIDEOS)
    return os.path.join(videos or os.path.expanduser("~/Videos"), "VertiRec")


DEFAULTS = {
    "time_limit": DEFAULT_LIMIT,
    "fps": 30,
    "frame_height": 0,  # 0 = choose automatically from the screen size
    "frame_x": None,
    "frame_y": None,
    "click_effects": True,
    "countdown": 3,
    "output_dir": _default_output_dir(),
    "restore_token": None,
    "language": None,  # None = follow the system language
}


def _int_or_none(value):
    return value if isinstance(value, int) and not isinstance(value, bool) else None


def _validate(key, value):
    """Return `value` if it is acceptable for `key`, otherwise the default.

    The file is only written by VertiRec, but a damaged or hand-edited file
    must never crash the app or put unexpected values into the recording
    pipeline (fps ends up in a GStreamer pipeline description).
    """
    allowed = {
        "time_limit": {secs for secs, _ in TIME_LIMITS},
        "fps": {30, 60},
        "countdown": {0, 3, 5},
        "language": {None, "en", "tr"},
    }
    if key in allowed:
        return value if value in allowed[key] and not isinstance(value, bool) else DEFAULTS[key]
    if key == "frame_height":
        v = _int_or_none(value)
        return v if v is not None and 0 <= v <= 8640 else DEFAULTS[key]
    if key in ("frame_x", "frame_y"):
        return _int_or_none(value)
    if key == "click_effects":
        return value if isinstance(value, bool) else DEFAULTS[key]
    if key in ("output_dir", "restore_token"):
        return value if isinstance(value, str) and value else DEFAULTS[key]
    return DEFAULTS[key]


class Config(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            with open(CONFIG_FILE) as f:
                data = json.load(f)
            if isinstance(data, dict):
                self.update({k: _validate(k, v) for k, v in data.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True, mode=0o700)
            tmp = CONFIG_FILE.with_suffix(".tmp")
            # 0600: the file holds the screen-sharing restore token.
            fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
            with os.fdopen(fd, "w") as f:
                json.dump(dict(self), f, indent=2)
            os.replace(tmp, CONFIG_FILE)
        except OSError as e:
            print(f"vertirec: could not save config: {e}")
