# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""The on-screen 9:16 recording frame.

It is an override-redirect (popup) X11 window, so VertiRec can position it
freely and always knows its absolute coordinates. Only the decorations are
drawn and clickable: the interior is fully transparent and click-through, so
you can keep working inside the area you are recording.

    +---------------------------+
    | ::  0:12 / 3:00       (o) |  <- top bar: drag to move, (o) record/stop
    +---------------------------+
    |                           |  <- border (outside the recorded area)
    |      recorded area        |
    |          (9:16)           |
    |                           |
    +---------------------------+
    |  608 x 1080          ////|  <- footer: drag to move, grip to resize
    +---------------------------+
"""

import math

import cairo
from gi.repository import Gdk, GLib, Gtk, Pango, PangoCairo

from vertirec.i18n import _

BAR = 36       # top bar height
BORDER = 3     # border thickness around the recorded area
FOOT = 22      # footer height
GRIP = 44      # width of the resize grip at the right of the footer
MIN_HEIGHT = 320
STEP = 16      # interior height is a multiple of 16 -> exact 9:16 ratio

COLOR_IDLE = (0.21, 0.52, 0.89)        # GNOME blue
COLOR_REC = (0.88, 0.11, 0.14)         # red
COLOR_WARN = (1.0, 0.47, 0.0)          # orange
COLOR_COUNTDOWN = (0.96, 0.76, 0.07)   # yellow


def snap_height(h):
    return max(MIN_HEIGHT, int(round(h / STEP)) * STEP)


def width_for(h):
    return h * 9 // 16


def fmt_time(seconds):
    seconds = max(0, int(seconds))
    return f"{seconds // 60}:{seconds % 60:02d}"


class RecordingFrame(Gtk.Window):
    def __init__(self, height, x=None, y=None, on_record=None, on_changed=None):
        super().__init__(type=Gtk.WindowType.POPUP)
        self.on_record = on_record      # callback()
        self.on_changed = on_changed    # callback(final: bool)

        self.ih = snap_height(height)
        self.iw = width_for(self.ih)
        self.recording = False
        self.countdown = None
        self.elapsed = 0.0
        self.limit = 180
        self._drag = None

        screen = self.get_screen()
        visual = screen.get_rgba_visual()
        if visual is not None and screen.is_composited():
            self.set_visual(visual)
        self.set_app_paintable(True)
        self.set_title("VertiRec frame")

        self.add_events(
            Gdk.EventMask.BUTTON_PRESS_MASK
            | Gdk.EventMask.BUTTON_RELEASE_MASK
            | Gdk.EventMask.POINTER_MOTION_MASK
            | Gdk.EventMask.SCROLL_MASK
        )
        self.connect("draw", self._on_draw)
        self.connect("button-press-event", self._on_press)
        self.connect("button-release-event", self._on_release)
        self.connect("motion-notify-event", self._on_motion)
        self.connect("scroll-event", self._on_scroll)
        self.connect("realize", lambda *_: self._update_shape())

        mon = self._monitor_geometry_at(0, 0)
        if self.ih > mon.height - BAR - FOOT - 2 * BORDER:
            self.ih = snap_height((mon.height - BAR - FOOT - 2 * BORDER) * 0.85)
            self.iw = width_for(self.ih)
        if x is None or y is None:
            # Centre on the primary monitor.
            x = mon.x + (mon.width - self.iw) // 2 - BORDER
            y = mon.y + (mon.height - self.ih) // 2 - BAR - BORDER
        self.wx, self.wy = int(x), int(y)
        self._apply_geometry()

    # ------------------------------------------------------------ geometry
    @property
    def win_w(self):
        return self.iw + 2 * BORDER

    @property
    def win_h(self):
        return BAR + self.ih + 2 * BORDER + FOOT

    def region(self):
        """Recorded area in global (logical) screen coordinates."""
        return (self.wx + BORDER, self.wy + BAR + BORDER, self.iw, self.ih)

    def _monitor_geometry_at(self, x, y):
        display = Gdk.Display.get_default()
        mon = display.get_monitor_at_point(int(x), int(y)) or display.get_primary_monitor()
        if mon is None:
            mon = display.get_monitor(0)
        return mon.get_geometry()

    def _clamp_position(self, wx, wy):
        """Keep the recorded area inside the monitor under its centre."""
        cx = wx + BORDER + self.iw // 2
        cy = wy + BAR + BORDER + self.ih // 2
        m = self._monitor_geometry_at(cx, cy)
        ix = min(max(wx + BORDER, m.x), m.x + m.width - self.iw)
        iy = min(max(wy + BAR + BORDER, m.y), m.y + m.height - self.ih)
        return ix - BORDER, iy - BAR - BORDER

    def _apply_geometry(self):
        self.wx, self.wy = self._clamp_position(self.wx, self.wy)
        self.set_size_request(self.win_w, self.win_h)
        self.resize(self.win_w, self.win_h)
        self.move(self.wx, self.wy)
        self._update_shape()
        self.queue_draw()

    def set_interior_height(self, h, final=True):
        if self.recording or self.countdown is not None:
            return
        m = self._monitor_geometry_at(*self.region()[:2])
        h = min(snap_height(h), (m.height // STEP) * STEP)
        if h == self.ih:
            return
        # Keep the centre of the frame where it is.
        cx = self.wx + self.win_w / 2
        self.ih, self.iw = h, width_for(h)
        self.wx = int(cx - self.win_w / 2)
        self._apply_geometry()
        if self.on_changed:
            self.on_changed(final)

    def _update_shape(self):
        """Only the bar, border and footer receive clicks."""
        w, h = self.win_w, self.win_h
        rects = [
            (0, 0, w, BAR + BORDER),                            # bar + top border
            (0, BAR + BORDER, BORDER, self.ih),                 # left border
            (w - BORDER, BAR + BORDER, BORDER, self.ih),        # right border
            (0, BAR + BORDER + self.ih, w, BORDER + FOOT),      # bottom border + footer
        ]
        region = cairo.Region([cairo.RectangleInt(*r) for r in rects])
        self.input_shape_combine_region(region)

    # ------------------------------------------------------------ state
    def set_state(self, recording, elapsed=0.0, limit=None, countdown=None):
        self.recording = recording
        self.elapsed = elapsed
        self.countdown = countdown
        if limit is not None:
            self.limit = limit
        self.queue_draw()

    # ------------------------------------------------------------ drawing
    def _accent(self):
        if self.countdown is not None:
            return COLOR_COUNTDOWN
        if self.recording:
            remaining = self.limit - self.elapsed
            if remaining <= 10 and int(self.elapsed * 2) % 2:
                return COLOR_WARN
            return COLOR_REC
        return COLOR_IDLE

    def _record_button_center(self):
        return self.win_w - BAR / 2, BAR / 2

    def _on_draw(self, _widget, cr):
        w, h = self.win_w, self.win_h
        cr.set_operator(cairo.OPERATOR_SOURCE)
        cr.set_source_rgba(0, 0, 0, 0)
        cr.paint()
        cr.set_operator(cairo.OPERATOR_OVER)
        accent = self._accent()

        # Top bar (rounded top corners).
        r = 8
        cr.new_path()
        cr.arc(r, r, r, math.pi, 1.5 * math.pi)
        cr.arc(w - r, r, r, 1.5 * math.pi, 2 * math.pi)
        cr.line_to(w, BAR)
        cr.line_to(0, BAR)
        cr.close_path()
        cr.set_source_rgba(0.12, 0.12, 0.14, 0.94)
        cr.fill()

        # Footer (rounded bottom corners).
        fy = BAR + 2 * BORDER + self.ih
        cr.new_path()
        cr.move_to(0, fy)
        cr.line_to(w, fy)
        cr.arc(w - r, h - r, r, 0, 0.5 * math.pi)
        cr.arc(r, h - r, r, 0.5 * math.pi, math.pi)
        cr.close_path()
        cr.set_source_rgba(0.12, 0.12, 0.14, 0.94)
        cr.fill()

        # Border around the recorded area (entirely outside of it).
        cr.set_source_rgb(*accent)
        cr.rectangle(0, BAR, w, BORDER)
        cr.rectangle(0, BAR + BORDER + self.ih, w, BORDER)
        cr.rectangle(0, BAR + BORDER, BORDER, self.ih)
        cr.rectangle(w - BORDER, BAR + BORDER, BORDER, self.ih)
        cr.fill()

        # Drag grip dots.
        cr.set_source_rgba(1, 1, 1, 0.45)
        for i in range(3):
            for j in range(2):
                cr.arc(12 + j * 6, BAR / 2 - 6 + i * 6, 1.6, 0, 2 * math.pi)
                cr.fill()

        # Timer / countdown text.
        if self.countdown is not None:
            text = _("Starting in {n}…").format(n=self.countdown)
        elif self.recording:
            text = f"● {fmt_time(self.elapsed)} / {fmt_time(self.limit)}"
        else:
            text = f"0:00 / {fmt_time(self.limit)}"
        self._text(cr, text, 28, BAR / 2, 11, bold=True,
                   color=(1, 0.55, 0.55) if self.recording and self.countdown is None else (1, 1, 1))

        # Record / stop button.
        bx, by = self._record_button_center()
        cr.new_path()
        cr.arc(bx, by, 12, 0, 2 * math.pi)
        cr.set_source_rgb(1, 1, 1)
        cr.set_line_width(2)
        cr.stroke()
        if self.recording or self.countdown is not None:
            cr.set_source_rgb(*COLOR_REC)
            cr.rectangle(bx - 5.5, by - 5.5, 11, 11)
        else:
            cr.set_source_rgb(*COLOR_REC)
            cr.arc(bx, by, 8, 0, 2 * math.pi)
        cr.fill()

        # Footer: size info + resize grip.
        self._text(cr, f"{self.iw}×{self.ih} → 1080×1920", 10, fy + FOOT / 2 + BORDER / 2, 8.5,
                   color=(1, 1, 1, 0.7))
        if not self.recording:
            cr.set_source_rgba(1, 1, 1, 0.5)
            cr.set_line_width(1.2)
            gx, gy = w - 10, h - 5
            for k in (6, 11, 16):
                cr.move_to(gx - k, gy)
                cr.line_to(gx, gy - k)
            cr.stroke()

    def _text(self, cr, text, x, cy, size, bold=False, color=(1, 1, 1)):
        layout = PangoCairo.create_layout(cr)
        font = Pango.FontDescription.from_string(f"Sans {'Bold ' if bold else ''}{size}")
        layout.set_font_description(font)
        layout.set_text(text, -1)
        layout.set_width(int((self.win_w - x - BAR - 4) * Pango.SCALE))
        layout.set_ellipsize(Pango.EllipsizeMode.END)
        _, logical = layout.get_pixel_extents()
        cr.move_to(x, cy - logical.height / 2)
        cr.set_source_rgba(*color) if len(color) == 4 else cr.set_source_rgb(*color)
        PangoCairo.show_layout(cr, layout)
        # show_layout leaves a current point behind; clear it so the next
        # arc() does not draw a connecting line from the text.
        cr.new_path()

    # ------------------------------------------------------------ input
    def _hit(self, x, y):
        if y < BAR:
            bx, by = self._record_button_center()
            if (x - bx) ** 2 + (y - by) ** 2 <= 15 ** 2:
                return "record"
            return "move"
        if y >= BAR + 2 * BORDER + self.ih:
            return "resize" if x >= self.win_w - GRIP else "move"
        return "move"  # thin side borders

    def _on_press(self, _w, ev):
        if ev.button != 1 or ev.type != Gdk.EventType.BUTTON_PRESS:
            return True
        hit = self._hit(ev.x, ev.y)
        if hit == "record":
            if self.on_record:
                self.on_record()
        elif hit == "move":
            self._drag = ("move", ev.x_root - self.wx, ev.y_root - self.wy)
        elif hit == "resize" and not self.recording and self.countdown is None:
            self._drag = ("resize", ev.y_root, self.ih)
        return True

    def _on_motion(self, _w, ev):
        if not self._drag:
            win = self.get_window()
            if win:
                hit = self._hit(ev.x, ev.y)
                name = {"record": "pointer", "move": "grab", "resize": "se-resize"}[hit]
                if hit == "resize" and self.recording:
                    name = "grab"
                win.set_cursor(Gdk.Cursor.new_from_name(self.get_display(), name))
            return True
        kind = self._drag[0]
        if kind == "move":
            _, ox, oy = self._drag
            nx, ny = self._clamp_position(int(ev.x_root - ox), int(ev.y_root - oy))
            if (nx, ny) != (self.wx, self.wy):
                self.wx, self.wy = nx, ny
                self.move(nx, ny)
                if self.on_changed:
                    self.on_changed(False)
        else:
            _, start_y, start_h = self._drag
            new_h = snap_height(start_h + (ev.y_root - start_y))
            if new_h != self.ih:
                # Resize from the bottom-right: keep the top-left corner fixed.
                m = self._monitor_geometry_at(*self.region()[:2])
                new_h = min(new_h, (m.height // STEP) * STEP)
                self.ih, self.iw = new_h, width_for(new_h)
                self._apply_geometry()
                if self.on_changed:
                    self.on_changed(False)
        return True

    def _on_release(self, _w, ev):
        if ev.button == 1 and self._drag:
            self._drag = None
            if self.on_changed:
                self.on_changed(True)
        return True

    def _on_scroll(self, _w, ev):
        if self.recording or self.countdown is not None:
            return True
        delta = 0
        if ev.direction == Gdk.ScrollDirection.UP:
            delta = STEP * 2
        elif ev.direction == Gdk.ScrollDirection.DOWN:
            delta = -STEP * 2
        elif ev.direction == Gdk.ScrollDirection.SMOOTH:
            ok, _dx, dy = ev.get_scroll_deltas()
            if ok and dy:
                delta = -STEP * 2 if dy > 0 else STEP * 2
        if delta:
            self.set_interior_height(self.ih + delta)
        return True
