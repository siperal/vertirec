"""Client for the 'VertiRec Click Effects' GNOME Shell extension."""

from gi.repository import Gio, GLib

UUID = "vertirec-clicks@vertirec.github.io"
BUS_NAME = "org.gnome.Shell"
PATH = "/io/github/vertirec/Clicks"
IFACE = "io.github.vertirec.Clicks"



class ClickEffects:
    def __init__(self):
        self.bus = Gio.bus_get_sync(Gio.BusType.SESSION, None)

    def _call(self, dest_path, iface, method, args=None, reply=None, timeout=1000):
        return self.bus.call_sync(
            BUS_NAME, dest_path, iface, method, args,
            GLib.VariantType(reply) if reply else None,
            Gio.DBusCallFlags.NO_AUTO_START, timeout, None)

    def available(self):
        try:
            self._call(PATH, IFACE, "Ping", reply="(u)")
            return True
        except GLib.Error:
            return False

    def status(self):
        """Return (ok: bool, human readable status)."""
        if self.available():
            return True, "Click effects ready"
        try:
            info = self._call("/org/gnome/Shell", "org.gnome.Shell.Extensions",
                              "GetExtensionInfo", GLib.Variant("(s)", (UUID,)),
                              reply="(a{sv})")[0]
        except GLib.Error:
            info = {}
        if not info:
            return False, ("Click-effect extension is not loaded. Run ./install.sh, "
                           "then log out and back in once.")
        return False, "Click-effect extension is installed but disabled."

    def try_enable(self):
        try:
            self._call("/org/gnome/Shell", "org.gnome.Shell.Extensions",
                       "EnableExtension", GLib.Variant("(s)", (UUID,)), reply="(b)")
        except GLib.Error:
            pass
        return self.available()

    def start(self):
        try:
            self._call(PATH, IFACE, "Start")
            return True
        except GLib.Error:
            return False

    def stop(self):
        try:
            self._call(PATH, IFACE, "Stop")
        except GLib.Error:
            pass
