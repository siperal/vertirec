# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""Client for the 'VertiRec Click Effects' GNOME Shell extension.

The extension owns its own bus name (com.siperal.VertiRec.Clicks), so this
works from inside the Flatpak sandbox with a single --talk-name permission.
Installing/enabling goes through org.gnome.Shell.Extensions; installation
uses GNOME Shell's own confirmation dialog and downloads the extension from
extensions.gnome.org.
"""

import os

from gi.repository import Gio, GLib

UUID = "vertirec-clicks@siperal.com"
BUS_NAME = "com.siperal.VertiRec.Clicks"
PATH = "/com/siperal/VertiRec/Clicks"
IFACE = "com.siperal.VertiRec.Clicks"
# Where the extension zip is published while it is not on extensions.gnome.org.
RELEASES_URL = "https://github.com/siperal/vertirec/releases/latest"

SHELL = "org.gnome.Shell.Extensions"
SHELL_PATH = "/org/gnome/Shell/Extensions"

# org.gnome.Shell.Extensions states (GNOME 45+)
ACTIVE, INACTIVE, ERROR, OUT_OF_DATE = 1, 2, 3, 4

# Status values returned by status(): (ok, message, action)
# action: None, "install", "enable" or "logout"
READY = (True, "Click effects ready", None)

IN_FLATPAK = os.path.exists("/.flatpak-info")


class ClickEffects:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def _call(self, dest, path, iface, method, args=None, reply=None, timeout=1000):
        return self.bus.call_sync(
            dest, path, iface, method, args,
            GLib.VariantType(reply) if reply else None,
            Gio.DBusCallFlags.NO_AUTO_START, timeout, None)

    def available(self):
        try:
            self._call(BUS_NAME, PATH, IFACE, "Ping", reply="(u)")
            return True
        except GLib.Error:
            return False

    def _info(self):
        try:
            return self._call(SHELL, SHELL_PATH, SHELL, "GetExtensionInfo",
                              GLib.Variant("(s)", (UUID,)), reply="(a{sv})")[0]
        except GLib.Error:
            return None  # Shell not reachable (or not permitted)

    def status(self):
        """Return (ok, untranslated message, action)."""
        if self.available():
            return READY
        info = self._info()
        if info:
            state = int(info.get("state", 0))
            if state == INACTIVE:
                return (False, "The click-effect extension is installed but turned off.",
                        "enable")
            if state == OUT_OF_DATE:
                return (False, "The click-effect extension does not support this GNOME "
                               "version yet.", None)
            if state == ERROR:
                return (False, "The click-effect extension failed to load.", None)
            return (False, "The click-effect extension is installed but turned off.",
                    "enable")
        if not IN_FLATPAK:
            local = os.path.join(GLib.get_user_data_dir(), "gnome-shell", "extensions", UUID)
            if os.path.isdir(local):
                return (False, "Log out and back in once to activate click effects.",
                        "logout")
        return (False, "Click effects need the free “VertiRec Click Effects” GNOME "
                       "extension.", "install")

    def enable(self):
        try:
            self._call(SHELL, SHELL_PATH, SHELL, "EnableExtension",
                       GLib.Variant("(s)", (UUID,)), reply="(b)")
        except GLib.Error:
            pass
        return self.available()

    def install(self, callback):
        """Ask GNOME Shell to install the extension from extensions.gnome.org.

        GNOME Shell shows its own confirmation dialog. `callback(ok, manual)`
        is called when done. If the Shell cannot install it (e.g. the extension
        is not on extensions.gnome.org), the GitHub releases page is opened
        instead and `manual` is True.
        """
        def done(bus, res):
            manual = False
            try:
                result = bus.call_finish(res).unpack()[0]
                ok = result == "successful"
            except GLib.Error as e:
                print(f"vertirec: InstallRemoteExtension failed: {e.message}")
                ok = False
                manual = True
                try:
                    Gio.AppInfo.launch_default_for_uri(RELEASES_URL, None)
                except GLib.Error as e2:
                    print(f"vertirec: could not open {RELEASES_URL}: {e2.message}")
            callback(ok and self.available(), manual)

        self.bus.call(SHELL, SHELL_PATH, SHELL, "InstallRemoteExtension",
                      GLib.Variant("(s)", (UUID,)), GLib.VariantType("(s)"),
                      Gio.DBusCallFlags.NONE, 5 * 60 * 1000, None, done)

    def start(self):
        try:
            self._call(BUS_NAME, PATH, IFACE, "Start")
            return True
        except GLib.Error:
            return False

    def stop(self):
        try:
            self._call(BUS_NAME, PATH, IFACE, "Stop")
        except GLib.Error:
            pass
