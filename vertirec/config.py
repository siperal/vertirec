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


class Config(dict):
    def __init__(self):
        super().__init__(DEFAULTS)
        try:
            with open(CONFIG_FILE) as f:
                data = json.load(f)
            self.update({k: v for k, v in data.items() if k in DEFAULTS})
        except (OSError, ValueError):
            pass

    def save(self):
        try:
            CONFIG_DIR.mkdir(parents=True, exist_ok=True)
            tmp = CONFIG_FILE.with_suffix(".tmp")
            with open(tmp, "w") as f:
                json.dump(dict(self), f, indent=2)
            os.replace(tmp, CONFIG_FILE)
        except OSError as e:
            print(f"vertirec: could not save config: {e}")
