# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
import os
import sys

# The recording frame must know (and set) its absolute position on screen.
# Native Wayland clients cannot do that, so VertiRec runs through XWayland.
os.environ["GDK_BACKEND"] = "x11"

import gi  # noqa: E402

for _ns, _ver in (("Gtk", "3.0"), ("Gdk", "3.0"), ("Pango", "1.0"), ("PangoCairo", "1.0"),
                  ("Gst", "1.0"), ("Xdp", "1.0")):
    gi.require_version(_ns, _ver)
gi.require_foreign("cairo")

from vertirec.app import main  # noqa: E402

sys.exit(main())
