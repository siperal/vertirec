# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""Screen capture through the xdg-desktop-portal ScreenCast API + GStreamer.

    portal (monitor, cursor embedded) -> pipewiresrc -> videocrop (frame area)
    -> scale to 1080x1920 -> constant frame rate -> H.264 High -> MP4

The crop is re-evaluated for every frame, so the frame can be dragged around
while recording (the recorded area follows it).
"""

import os

import gi

gi.require_version("Gst", "1.0")
gi.require_version("Xdp", "1.0")
from gi.repository import Gio, GLib, GObject, Gst, Xdp  # noqa: E402

from vertirec.config import OUTPUT_HEIGHT, OUTPUT_WIDTH  # noqa: E402

Gst.init(None)

PIPELINE = (
    "pipewiresrc name=src do-timestamp=true keepalive-time=100 "
    "! queue max-size-buffers=4 leaky=downstream "
    "! videocrop name=crop "
    "! videoconvert n-threads=4 "
    "! videoscale n-threads=4 method=lanczos add-borders=false "
    f"! video/x-raw,format=I420,width={OUTPUT_WIDTH},height={OUTPUT_HEIGHT},pixel-aspect-ratio=1/1 "
    "! videorate "
    "! video/x-raw,framerate={fps}/1 "
    "! queue max-size-buffers=0 max-size-bytes=0 max-size-time=3000000000 "
    "! videoconvert "
    "! {encoder} "
    "! h264parse "
    "! mp4mux faststart=true "
    "! filesink name=sink"
)


# H.264 encoders in order of preference: (element, pipeline fragment).
# x264 gives the best quality for screen content; the others are fallbacks
# for systems without it (e.g. Fedora without RPM Fusion).
ENCODERS = [
    ("x264enc", "x264enc name=enc speed-preset=veryfast pass=qual quantizer=19 "
                "key-int-max={gop} threads=0 ! video/x-h264,profile=high,stream-format=avc"),
    ("openh264enc", "openh264enc name=enc usage-type=screen complexity=high "
                    "rate-control=bitrate bitrate={bps} gop-size={gop}"),
    ("vah264enc", "vah264enc name=enc bitrate={kbps} key-int-max={gop}"),
    ("nvh264enc", "nvh264enc name=enc bitrate={kbps} gop-size={gop}"),
]


def pick_encoder(fps):
    kbps = 12000 if fps <= 30 else 16000
    for element, fragment in ENCODERS:
        if Gst.ElementFactory.find(element) is not None:
            return element, (fragment.replace("{gop}", str(fps * 2))
                             .replace("{kbps}", str(kbps))
                             .replace("{bps}", str(kbps * 1000)))
    return None, None


class Recorder(GObject.Object):
    __gsignals__ = {
        # Screen sharing was granted; call begin() to start capturing.
        "ready": (GObject.SignalFlags.RUN_FIRST, None, ()),
        # Emitted when the first frame has been captured.
        "started": (GObject.SignalFlags.RUN_FIRST, None, ()),
        # Emitted when the file has been finalized (path, or "" on failure).
        "stopped": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
        # (English message template, detail): the app translates the template
        # and fills "{detail}" with the (untranslated) technical error.
        "error": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
        "warning": (GObject.SignalFlags.RUN_FIRST, None, (str, str)),
        "restore-token": (GObject.SignalFlags.RUN_FIRST, None, (str,)),
    }

    def __init__(self):
        super().__init__()
        self.portal = Xdp.Portal.new()
        self.session = None
        self.pipeline = None
        self._node_id = None
        self.path = ""
        self.fps = 30
        self.pw_fd = -1
        self.path = None
        self.region = (0, 0, 2, 2)   # logical screen coords of the area to record
        self.monitor = None          # (x, y, w, h) logical geometry of captured monitor
        self._applied_crop = None
        self._started = False
        self._stopping = False
        self._stop_timeout = 0
        self._cancellable = None
        self._warned_clamp = False

    @property
    def busy(self):
        return self.session is not None or self.pipeline is not None or self._cancellable is not None

    # ------------------------------------------------------------ public API
    def prepare(self, region, restore_token=None):
        """Ask the portal for screen access. Emits "ready" (or "stopped")."""
        if self.busy:
            return
        self.region = tuple(region)
        self._node_id = None
        self._started = False
        self._stopping = False
        self._applied_crop = None
        self._warned_clamp = False
        self._cancellable = Gio.Cancellable()
        self.portal.create_screencast_session(
            Xdp.OutputType.MONITOR,
            Xdp.ScreencastFlags.NONE,
            Xdp.CursorMode.EMBEDDED,
            Xdp.PersistMode.PERSISTENT,
            restore_token,
            self._cancellable,
            self._on_session_created,
        )

    def begin(self, path, fps=30):
        """Start capturing after "ready" was emitted."""
        if self._node_id is None or self.pipeline is not None:
            return
        self.path = path
        self.fps = fps
        self._build_pipeline(self._node_id)

    def cancel(self):
        """Abort before begin() (e.g. during the countdown)."""
        if self.pipeline is None:
            if self._cancellable is not None:
                self._cancellable.cancel()
            else:
                self._fail("")

    def set_region(self, region):
        # A plain tuple assignment is atomic; the streaming thread picks it up
        # on the next frame.
        self.region = tuple(region)

    def stop(self):
        if self.pipeline is None:
            self.cancel()
            return
        if self._stopping:
            return
        self._stopping = True
        self.pipeline.send_event(Gst.Event.new_eos())
        # Safety net in case EOS never makes it through.
        self._stop_timeout = GLib.timeout_add_seconds(8, self._force_stop)

    # ------------------------------------------------------------ portal
    def _on_session_created(self, portal, result):
        try:
            self.session = portal.create_screencast_session_finish(result)
        except GLib.Error as e:
            cancelled = e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)
            self._fail("" if cancelled else "Could not create a screen cast session: {detail}",
                       e.message)
            return
        self._closed_id = self.session.connect("closed", self._on_session_closed)
        self.session.start(None, self._cancellable, self._on_session_started)

    def _on_session_started(self, session, result):
        try:
            ok = session.start_finish(result)
        except GLib.Error as e:
            cancelled = (e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED)
                         or "cancel" in e.message.lower())
            self._fail("" if cancelled else "Screen sharing was not started: {detail}", e.message)
            return
        if not ok:
            self._fail("")
            return
        token = session.get_restore_token()
        if token:
            self.emit("restore-token", token)

        streams = session.get_streams().unpack()
        if not streams:
            self._fail("The portal did not return any screen stream.")
            return
        node_id, props = self._pick_stream(streams)
        px, py = props.get("position", (0, 0))
        sw, sh = props.get("size", (0, 0))
        self.monitor = (px, py, sw, sh)
        self.pw_fd = session.open_pipewire_remote()
        self._cancellable = None
        self._node_id = node_id
        self.emit("ready")

    def _pick_stream(self, streams):
        rx, ry, rw, rh = self.region
        cx, cy = rx + rw / 2, ry + rh / 2
        for node_id, props in streams:
            px, py = props.get("position", (0, 0))
            sw, sh = props.get("size", (0, 0))
            if px <= cx < px + sw and py <= cy < py + sh:
                return node_id, props
        self.emit("warning", "The recording frame is not on the monitor you shared; recording "
                             "the closest part of the shared monitor.", "")
        return streams[0]

    def _on_session_closed(self, _session):
        # E.g. the user clicked "Stop sharing" in the GNOME top bar.
        if self.pipeline is None:
            self._fail("")
        elif not self._stopping:
            self.stop()

    # ------------------------------------------------------------ pipeline
    def _build_pipeline(self, node_id):
        element, encoder = pick_encoder(self.fps)
        if encoder is None:
            self._fail("No H.264 video encoder is available (install x264 or OpenH264 "
                       "for GStreamer).")
            return
        print(f"vertirec: using {element}")
        try:
            desc = PIPELINE.replace("{fps}", str(self.fps)).replace("{encoder}", encoder)
            self.pipeline = Gst.parse_launch(desc)
        except GLib.Error as e:
            self._fail("Could not build the GStreamer pipeline: {detail}", e.message)
            return
        src = self.pipeline.get_by_name("src")
        src.set_property("fd", self.pw_fd)
        src.set_property("path", str(node_id))
        self.pipeline.get_by_name("sink").set_property("location", self.path)

        crop = self.pipeline.get_by_name("crop")
        self._crop = crop
        crop.get_static_pad("sink").add_probe(Gst.PadProbeType.BUFFER, self._on_frame)

        bus = self.pipeline.get_bus()
        bus.add_signal_watch()
        bus.connect("message::eos", self._on_eos)
        bus.connect("message::error", self._on_error)

        os.makedirs(os.path.dirname(self.path), exist_ok=True)
        if self.pipeline.set_state(Gst.State.PLAYING) == Gst.StateChangeReturn.FAILURE:
            self._fail("Could not start recording (pipeline failed to start).")

    def _on_frame(self, pad, info):
        """Streaming thread: update the crop rectangle before each frame."""
        caps = pad.get_current_caps()
        if caps is None:
            return Gst.PadProbeReturn.OK
        s = caps.get_structure(0)
        fw, fh = s.get_value("width"), s.get_value("height")
        crop = self._compute_crop(fw, fh)
        if crop != self._applied_crop:
            left, top, right, bottom = crop
            self._crop.set_property("left", left)
            self._crop.set_property("top", top)
            self._crop.set_property("right", right)
            self._crop.set_property("bottom", bottom)
            self._applied_crop = crop
        if not self._started:
            self._started = True
            GLib.idle_add(self.emit, "started")
        return Gst.PadProbeReturn.OK

    def _compute_crop(self, fw, fh):
        mx, my, mw, mh = self.monitor
        if not mw or not mh:
            mw, mh = fw, fh
        # Logical -> physical pixels (handles HiDPI / fractional scaling).
        sx, sy = fw / mw, fh / mh
        rx, ry, rw, rh = self.region
        cw = min(fw, max(2, round(rw * sx)))
        ch = min(fh, max(2, round(rh * sy)))
        left = round((rx - mx) * sx)
        top = round((ry - my) * sy)
        cl = min(max(0, left), fw - cw)
        ct = min(max(0, top), fh - ch)
        if (cl, ct) != (left, top) and not self._warned_clamp:
            self._warned_clamp = True
            GLib.idle_add(self.emit, "warning",
                          "Part of the frame is outside the shared monitor.", "")
        return cl, ct, fw - cl - cw, fh - ct - ch

    def _on_eos(self, _bus, _msg):
        self._finish(self.path)

    def _on_error(self, _bus, msg):
        err, debug = msg.parse_error()
        print(f"vertirec: GStreamer error: {err.message}\n{debug}")
        self.emit("error", "Recording error: {detail}", err.message)
        self._finish(self.path if self._started and os.path.exists(self.path) else "")

    def _force_stop(self):
        self._stop_timeout = 0
        self._finish(self.path)
        return False

    def _finish(self, path):
        if self._stop_timeout:
            GLib.source_remove(self._stop_timeout)
            self._stop_timeout = 0
        if self.pipeline is not None:
            self.pipeline.get_bus().remove_signal_watch()
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
        self._teardown_session()
        if path and not self._started:
            # Nothing was captured; do not leave an empty file behind.
            try:
                os.unlink(path)
            except OSError:
                pass
            path = ""
        self.emit("stopped", path or "")

    def _teardown_session(self):
        if self.pw_fd >= 0:
            try:
                os.close(self.pw_fd)
            except OSError:
                pass
            self.pw_fd = -1
        if self.session is not None:
            try:
                self.session.disconnect(self._closed_id)
                self.session.close()
            except Exception:
                pass
            self.session = None
        self._cancellable = None
        self._node_id = None

    def _fail(self, message, detail=""):
        self._teardown_session()
        if self.pipeline is not None:
            self.pipeline.set_state(Gst.State.NULL)
            self.pipeline = None
        if message:
            self.emit("error", message, detail)
        self.emit("stopped", "")

