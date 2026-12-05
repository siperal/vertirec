# SPDX-License-Identifier: GPL-3.0-or-later
# SPDX-FileCopyrightText: 2026 Siperal
"""VertiRec main application: control window + recording frame."""

import os
import time

import gi

gi.require_version("Gtk", "3.0")
gi.require_version("Gdk", "3.0")
gi.require_version("Xdp", "1.0")
gi.require_foreign("cairo")
from gi.repository import Gdk, Gio, GLib, Gtk, Xdp  # noqa: E402

from vertirec import APP_ID, __version__  # noqa: E402
from vertirec.clicks import ClickEffects  # noqa: E402
from vertirec.config import TIME_LIMITS, Config  # noqa: E402
from vertirec.frame import STEP, RecordingFrame, fmt_time  # noqa: E402
from vertirec.i18n import LANGUAGES, _, get_language, set_language  # noqa: E402
from vertirec.recorder import Recorder  # noqa: E402

IDLE, PREPARING, COUNTDOWN, RECORDING, STOPPING = range(5)

MANUAL_EXTENSION_MSG = ("Download “vertirec-clicks@siperal.com.shell-extension.zip” from the page "
                        "that just opened, run “gnome-extensions install” on it, then log out "
                        "and back in once.")
WAITING_MSG = "Waiting for screen sharing permission… (choose the monitor the frame is on)"

CSS = b"""
.timer { font-size: 30px; font-weight: bold; font-feature-settings: "tnum"; }
.timer.recording { color: #e01b24; }
.record-button { font-size: 15px; font-weight: bold; padding: 10px 18px; }
.dim { opacity: 0.65; }
.brand { opacity: 0.55; }
.brand:hover { opacity: 0.9; }
"""

BRAND_URL = "https://www.siperal.com"


class ControlWindow(Gtk.ApplicationWindow):
    def __init__(self, app):
        super().__init__(application=app, title="VertiRec")
        self.app = app
        cfg = app.config
        self.set_resizable(False)
        self.set_icon_name(APP_ID)

        header = Gtk.HeaderBar(title="VertiRec", subtitle=_("Vertical recorder for Reels"),
                               show_close_button=True)
        self.set_titlebar(header)

        box = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, spacing=12,
                      margin=18, width_request=340)
        self.add(box)

        # Timer + progress
        self.timer = Gtk.Label(label="0:00 / 3:00")
        self.timer.get_style_context().add_class("timer")
        box.pack_start(self.timer, False, False, 0)
        self.progress = Gtk.ProgressBar()
        box.pack_start(self.progress, False, False, 0)

        self.record_btn = Gtk.Button(label=_("●  Record"))
        self.record_btn.get_style_context().add_class("record-button")
        self.record_btn.get_style_context().add_class("destructive-action")
        self.record_btn.set_tooltip_text(_("Start / stop recording (Ctrl+R)"))
        self.record_btn.connect("clicked", lambda *_: app.toggle_recording())
        box.pack_start(self.record_btn, False, False, 0)

        grid = Gtk.Grid(column_spacing=12, row_spacing=8)
        box.pack_start(grid, False, False, 0)
        row = 0

        def add_row(label, widget, tooltip=None):
            nonlocal row
            lbl = Gtk.Label(label=_(label), xalign=0)
            grid.attach(lbl, 0, row, 1, 1)
            widget.set_hexpand(True)
            grid.attach(widget, 1, row, 1, 1)
            if tooltip:
                lbl.set_tooltip_text(_(tooltip))
                widget.set_tooltip_text(_(tooltip))
            row += 1

        self.limit_combo = Gtk.ComboBoxText()
        for secs, label in TIME_LIMITS:
            self.limit_combo.append(str(secs), _(label))
        if not self.limit_combo.set_active_id(str(cfg["time_limit"])):
            self.limit_combo.set_active(1)
        self.limit_combo.connect("changed", self._on_limit_changed)
        add_row("Time limit", self.limit_combo,
                "Recording stops automatically at Instagram's Reels length limit.")

        self.fps_combo = Gtk.ComboBoxText()
        for fps in (30, 60):
            self.fps_combo.append(str(fps), _("{fps} fps").format(fps=fps))
        self.fps_combo.set_active_id(str(cfg["fps"]))
        self.fps_combo.connect("changed", self._on_fps_changed)
        add_row("Frame rate", self.fps_combo)

        self.size_spin = Gtk.SpinButton.new_with_range(320, 4320, STEP)
        self.size_spin.set_value(app.frame.ih)
        self._size_guard = False
        self.size_spin.connect("value-changed", self._on_size_changed)
        add_row("Frame height", self.size_spin,
                "On-screen height of the frame in pixels. The video is always 1080×1920; "
                "a taller frame gives a sharper result.")

        self.countdown_combo = Gtk.ComboBoxText()
        for n in (0, 3, 5):
            self.countdown_combo.append(str(n), _("Off") if n == 0 else _("{n} seconds").format(n=n))
        if not self.countdown_combo.set_active_id(str(cfg["countdown"])):
            self.countdown_combo.set_active_id("3")
        self.countdown_combo.connect("changed", self._on_countdown_changed)
        add_row("Countdown", self.countdown_combo)

        self.clicks_switch = Gtk.Switch(active=cfg["click_effects"], halign=Gtk.Align.START)
        self.clicks_switch.connect("notify::active", self._on_clicks_toggled)
        add_row("Click effects", self.clicks_switch,
                "Show a ripple at every mouse click in the recording.")
        clicks_box = Gtk.Box(spacing=8)
        self.clicks_status = Gtk.Label(xalign=0, wrap=True, max_width_chars=30, hexpand=True)
        self.clicks_status.get_style_context().add_class("dim")
        self.clicks_action = Gtk.Button(valign=Gtk.Align.CENTER, no_show_all=True)
        self.clicks_action.connect("clicked", lambda *_: app.clicks_action())
        clicks_box.pack_start(self.clicks_status, True, True, 0)
        clicks_box.pack_start(self.clicks_action, False, False, 0)
        grid.attach(clicks_box, 0, row, 2, 1)
        row += 1

        # A plain button + native chooser: inside Flatpak this uses the file
        # chooser portal, which also grants access to the chosen folder.
        self.folder_btn = Gtk.Button()
        folder_box = Gtk.Box(spacing=6)
        folder_box.pack_start(Gtk.Image.new_from_icon_name("folder-symbolic", Gtk.IconSize.BUTTON),
                              False, False, 0)
        self.folder_label = Gtk.Label(xalign=0, ellipsize=3)  # Pango.EllipsizeMode.END
        folder_box.pack_start(self.folder_label, True, True, 0)
        self.folder_btn.add(folder_box)
        self.folder_btn.connect("clicked", self._on_choose_folder)
        self._show_folder()
        add_row("Save to", self.folder_btn)

        # Status + last file
        self.status = Gtk.Label(xalign=0, wrap=True, max_width_chars=40, selectable=True)
        box.pack_start(self.status, False, False, 0)
        actions = Gtk.Box(spacing=6)
        self.open_file_btn = Gtk.Button(label=_("Play last recording"),
                                        sensitive=bool(app.last_file))
        self.open_file_btn.connect("clicked", lambda *_: app.open_last(False))
        self.open_dir_btn = Gtk.Button(label=_("Open folder"))
        self.open_dir_btn.connect("clicked", lambda *_: app.open_last(True))
        actions.pack_start(self.open_file_btn, True, True, 0)
        actions.pack_start(self.open_dir_btn, True, True, 0)
        box.pack_start(actions, False, False, 0)

        hint = Gtk.Label(
            label=_("Drag the frame's top bar to move it. Scroll on it or drag the bottom-right "
                    "corner to resize. Only what is inside the frame is recorded, and you can "
                    "drag it while recording."),
            xalign=0, wrap=True, max_width_chars=40)
        hint.get_style_context().add_class("dim")
        box.pack_start(hint, False, False, 0)

        # Bottom row: language picker (left), small branding link (right).
        # Both live in the control window only, never on the recording frame.
        bottom = Gtk.Box(spacing=6)
        box.pack_start(bottom, False, False, 0)

        self.lang_combo = Gtk.ComboBoxText(tooltip_text=_("Language"))
        for code, name in LANGUAGES:
            self.lang_combo.append(code, name)
        self.lang_combo.set_active_id(get_language())
        self.lang_combo.connect("changed", self._on_language_changed)
        globe = Gtk.Image.new_from_icon_name("preferences-desktop-locale-symbolic",
                                             Gtk.IconSize.MENU)
        globe.get_style_context().add_class("dim")
        bottom.pack_start(globe, False, False, 0)
        bottom.pack_start(self.lang_combo, False, False, 0)

        link = f'<a href="{BRAND_URL}" title="{BRAND_URL}">Siperal</a>'
        brand = Gtk.Label(valign=Gtk.Align.CENTER)
        brand.set_markup(f"<small>VertiRec {__version__} · "
                         f"{_('by {brand}').format(brand=link)}</small>")
        brand.get_style_context().add_class("brand")
        bottom.pack_end(brand, False, False, 0)

        accel = Gtk.AccelGroup()
        accel.connect(Gdk.keyval_from_name("r"), Gdk.ModifierType.CONTROL_MASK, 0,
                      lambda *_: app.toggle_recording() or True)
        self.add_accel_group(accel)
        self.connect("delete-event", self._on_delete)

    # ---------------------------------------------------------- handlers
    def _on_limit_changed(self, combo):
        self.app.config["time_limit"] = int(combo.get_active_id())
        self.app.config.save()
        self.app.refresh()

    def _on_fps_changed(self, combo):
        self.app.config["fps"] = int(combo.get_active_id())
        self.app.config.save()

    def _on_countdown_changed(self, combo):
        self.app.config["countdown"] = int(combo.get_active_id())
        self.app.config.save()

    def _on_size_changed(self, spin):
        if self._size_guard:
            return
        self.app.frame.set_interior_height(int(spin.get_value()))

    def set_size_value(self, h):
        self._size_guard = True
        self.size_spin.set_value(h)
        self._size_guard = False

    def _on_clicks_toggled(self, switch, _pspec):
        self.app.config["click_effects"] = switch.get_active()
        self.app.config.save()
        self.app.update_clicks_status()

    def _show_folder(self):
        path = self.app.config["output_dir"]
        self.folder_label.set_text(GLib.filename_display_basename(path))
        self.folder_btn.set_tooltip_text(path)

    def _on_choose_folder(self, _btn):
        chooser = Gtk.FileChooserNative.new(_("Save recordings to"), self,
                                            Gtk.FileChooserAction.SELECT_FOLDER, None, None)
        current = self.app.config["output_dir"]
        if os.path.isdir(current):
            chooser.set_current_folder(current)
        if chooser.run() == Gtk.ResponseType.ACCEPT and chooser.get_filename():
            self.app.config["output_dir"] = chooser.get_filename()
            self.app.config.save()
            self._show_folder()
        chooser.destroy()

    def _on_language_changed(self, combo):
        code = combo.get_active_id()
        if code and code != get_language():
            # Rebuild after this signal handler returns (it destroys this combo).
            GLib.idle_add(self.app.change_language, code)

    def _on_delete(self, *_args):
        return self.app.request_quit()


class VertiRecApp(Gtk.Application):
    def __init__(self):
        super().__init__(application_id=APP_ID, flags=Gio.ApplicationFlags.FLAGS_NONE)
        self.config = None
        self.window = None
        self.frame = None
        self.state = IDLE
        self.recorder = None
        self.clicks = None
        self.last_file = None
        self._t0 = 0.0
        self._tick_id = 0
        self._countdown_left = 0
        self._countdown_id = 0
        self._quit_after_stop = False
        self._clicks_running = False
        self._status = ("", {}, False)

    # ---------------------------------------------------------- startup
    def do_activate(self):
        if self.window:
            self.window.present()
            return
        self.config = Config()
        set_language(self.config["language"])
        provider = Gtk.CssProvider()
        provider.load_from_data(CSS)
        Gtk.StyleContext.add_provider_for_screen(
            Gdk.Screen.get_default(), provider, Gtk.STYLE_PROVIDER_PRIORITY_APPLICATION)

        self.recorder = Recorder()
        self.recorder.connect("ready", self._on_rec_ready)
        self.recorder.connect("started", self._on_rec_started)
        self.recorder.connect("stopped", self._on_rec_stopped)
        self.recorder.connect("error", self._on_rec_message)
        self.recorder.connect("warning", self._on_rec_message)
        self.recorder.connect("restore-token", self._on_restore_token)
        self.clicks = ClickEffects()
        self.portal = Xdp.Portal.new()
        try:
            os.makedirs(self.config["output_dir"], exist_ok=True)
        except OSError as e:
            print(f"vertirec: cannot create {self.config['output_dir']}: {e}")

        height = self.config["frame_height"] or self._default_frame_height()
        self.frame = RecordingFrame(height, self.config["frame_x"], self.config["frame_y"],
                                    on_record=self.toggle_recording,
                                    on_changed=self._on_frame_changed)
        self.window = ControlWindow(self)
        self.window.show_all()
        self.frame.show_all()
        self._place_control_window()

        self.update_clicks_status()
        self.set_status("Ready. Position the frame over what you want to record.")
        self.refresh()

    def _on_rec_message(self, _rec, template, detail):
        self.set_status(template, error=True, detail=detail)

    def change_language(self, code):
        """Switch the UI language and rebuild the control window."""
        if self.state != IDLE:
            self.window.lang_combo.set_active_id(get_language())
            return False
        set_language(code)
        self.config["language"] = code
        self.config.save()
        old = self.window
        x, y = old.get_position()
        self.window = ControlWindow(self)
        self.window.show_all()
        self.window.move(x, y)
        old.destroy()
        self.update_clicks_status()
        self._render_status()
        self.refresh()
        return False

    def _default_frame_height(self):
        display = Gdk.Display.get_default()
        mon = display.get_primary_monitor() or display.get_monitor(0)
        return int(mon.get_geometry().height * 0.8)

    def _place_control_window(self):
        # Put the control window next to the frame when it fits.
        display = Gdk.Display.get_default()
        mon = (display.get_primary_monitor() or display.get_monitor(0)).get_geometry()
        fx = self.frame.wx
        w, _h = self.window.get_size()
        if fx - w - 40 >= mon.x:
            self.window.move(fx - w - 40, mon.y + 80)
        elif fx + self.frame.win_w + 40 + w <= mon.x + mon.width:
            self.window.move(fx + self.frame.win_w + 40, mon.y + 80)

    # ---------------------------------------------------------- recording flow
    def toggle_recording(self):
        if self.state == IDLE:
            self._prepare()
        elif self.state in (PREPARING, COUNTDOWN):
            self._cancel()
        elif self.state == RECORDING:
            self._stop()

    def _prepare(self):
        self.state = PREPARING
        self.set_status(WAITING_MSG)
        self.recorder.prepare(self.frame.region(), self.config["restore_token"])
        self.refresh()

    def _on_restore_token(self, _rec, token):
        self.config["restore_token"] = token
        self.config.save()

    def _on_rec_ready(self, _rec):
        if self.state != PREPARING:
            return
        n = int(self.config["countdown"])
        if n <= 0:
            self._begin()
            return
        self.state = COUNTDOWN
        self._countdown_left = n
        self.set_status("Get ready…")
        self._countdown_id = GLib.timeout_add(1000, self._countdown_tick)
        self.refresh()

    def _countdown_tick(self):
        self._countdown_left -= 1
        if self._countdown_left <= 0:
            self._countdown_id = 0
            self._begin()
            return False
        self.refresh()
        return True

    def _begin(self):
        self.state = RECORDING
        self._t0 = 0.0
        name = time.strftime("VertiRec_%Y-%m-%d_%H-%M-%S.mp4")
        path = os.path.join(self.config["output_dir"], name)
        self.recorder.set_region(self.frame.region())
        self.recorder.begin(path, int(self.config["fps"]))
        if self.config["click_effects"]:
            self._clicks_running = self.clicks.start()
        self.set_status("Starting…")
        self.refresh()

    def _on_rec_started(self, _rec):
        self._t0 = time.monotonic()
        self.set_status("Recording… only the area inside the frame is captured.")
        if not self._tick_id:
            self._tick_id = GLib.timeout_add(100, self._tick)

    def _tick(self):
        if self.state != RECORDING:
            self._tick_id = 0
            return False
        limit = int(self.config["time_limit"])
        if self._t0 and self.elapsed() >= limit - 0.15:
            self.set_status("Time limit reached.")
            self._stop()
        self.refresh()
        return True

    def elapsed(self):
        return time.monotonic() - self._t0 if self._t0 else 0.0

    def _cancel(self):
        if self._countdown_id:
            GLib.source_remove(self._countdown_id)
            self._countdown_id = 0
        self.state = STOPPING
        self.recorder.cancel()

    def _stop(self):
        self.state = STOPPING
        self._stop_clicks()
        self.set_status("Finishing the video file…")
        self.recorder.stop()
        self.refresh()

    def _stop_clicks(self):
        if self._clicks_running:
            self.clicks.stop()
            self._clicks_running = False

    def _on_rec_stopped(self, _rec, path):
        self._stop_clicks()
        if self._countdown_id:
            GLib.source_remove(self._countdown_id)
            self._countdown_id = 0
        duration = self.elapsed()
        self._t0 = 0.0
        self.state = IDLE
        if path:
            self.last_file = path
            self.set_status("Saved {duration} video:\n{path}",
                            duration=fmt_time(duration), path=path)
            self.window.open_file_btn.set_sensitive(True)
            note = Gio.Notification.new(_("Recording saved"))
            note.set_body(os.path.basename(path))
            self.send_notification("saved", note)
        elif self._status[0] in (WAITING_MSG, "Get ready…", "Starting…"):
            self.set_status("Recording cancelled.")
        self.refresh()
        if self._quit_after_stop:
            self.quit()

    # ---------------------------------------------------------- UI updates
    def refresh(self):
        limit = int(self.config["time_limit"])
        elapsed = self.elapsed() if self.state == RECORDING else 0.0
        countdown = self._countdown_left if self.state == COUNTDOWN else None
        busy = self.state != IDLE
        self.frame.set_state(busy and self.state != PREPARING and countdown is None,
                             elapsed, limit, countdown)

        w = self.window
        w.timer.set_text(f"{fmt_time(elapsed)} / {fmt_time(limit)}" if countdown is None
                         else _("Starting in {n}…").format(n=countdown))
        ctx = w.timer.get_style_context()
        (ctx.add_class if self.state == RECORDING else ctx.remove_class)("recording")
        w.progress.set_fraction(min(1.0, elapsed / limit) if limit else 0.0)

        labels = {
            IDLE: "●  Record",
            PREPARING: "Cancel",
            COUNTDOWN: "Cancel",
            RECORDING: "■  Stop",
            STOPPING: "Saving…",
        }
        w.record_btn.set_label(_(labels[self.state]))
        w.record_btn.set_sensitive(self.state != STOPPING)
        for widget in (w.limit_combo, w.fps_combo, w.size_spin, w.countdown_combo,
                       w.folder_btn, w.clicks_switch, w.lang_combo):
            widget.set_sensitive(not busy)

    def set_status(self, template, error=False, **kwargs):
        """Show a status message. `template` is the untranslated English text;
        it is kept so it can be re-translated when the language changes."""
        self._status = (template, kwargs, error)
        if error:
            print(f"vertirec: {template.format(**kwargs)}")
        self._render_status()

    def _render_status(self):
        template, kwargs, error = self._status
        text = GLib.markup_escape_text(_(template).format(**kwargs))
        self.window.status.set_markup(
            f'<span foreground="#e66100">{text}</span>' if error else text)

    def update_clicks_status(self):
        w = self.window
        ok, text, action = (True, "", None)
        if self.config["click_effects"]:
            ok, text, action = self.clicks.status()
        self._clicks_next = action
        w.clicks_status.set_text("" if ok else _(text))
        w.clicks_status.set_visible(not ok)
        labels = {"install": "Install…", "enable": "Turn on"}
        if action in labels:
            w.clicks_action.set_label(_(labels[action]))
            w.clicks_action.set_sensitive(True)
            w.clicks_action.show()
        else:
            w.clicks_action.hide()

    def clicks_action(self):
        action = getattr(self, "_clicks_next", None)
        if action == "enable":
            self.clicks.enable()
            self.update_clicks_status()
        elif action == "install":
            self.window.clicks_action.set_sensitive(False)
            self.clicks.install(self._on_clicks_installed)

    def _on_clicks_installed(self, _ok, manual):
        self.update_clicks_status()
        if manual:
            # The releases page was opened in the browser; explain the rest.
            self.window.clicks_status.set_text(_(MANUAL_EXTENSION_MSG))
            self.window.clicks_status.show()

    def _on_frame_changed(self, final):
        self.recorder.set_region(self.frame.region())
        if final:
            self.window.set_size_value(self.frame.ih)
            self.config["frame_height"] = self.frame.ih
            self.config["frame_x"] = self.frame.wx
            self.config["frame_y"] = self.frame.wy
            self.config.save()

    def open_last(self, folder):
        """Play the last recording, or show it in the file manager.

        Uses the OpenURI portal, which works both inside and outside Flatpak."""
        flags = Xdp.OpenUriFlags.NONE
        if folder and self.last_file:
            uri = Gio.File.new_for_path(self.last_file).get_uri()
            self.portal.open_directory(None, uri, flags, None,
                                       self._on_opened, Xdp.Portal.open_directory_finish)
            return
        target = self.last_file if (self.last_file and not folder) else self.config["output_dir"]
        uri = Gio.File.new_for_path(target).get_uri()
        self.portal.open_uri(None, uri, flags, None, self._on_opened, Xdp.Portal.open_uri_finish)

    @staticmethod
    def _on_opened(portal, result, finish):
        try:
            finish(portal, result)
        except GLib.Error as e:
            if not e.matches(Gio.io_error_quark(), Gio.IOErrorEnum.CANCELLED):
                print(f"vertirec: could not open: {e.message}")

    def request_quit(self):
        """Returns True to keep the window open (still finishing a file)."""
        if self.state == IDLE:
            self.quit()
            return False
        self._quit_after_stop = True
        if self.state == RECORDING:
            self._stop()
        elif self.state in (PREPARING, COUNTDOWN):
            self._cancel()
        return True

    def do_shutdown(self):
        if self.clicks:
            self._stop_clicks()
        if self.frame:
            self.frame.destroy()
        Gtk.Application.do_shutdown(self)


def main():
    GLib.set_application_name("VertiRec")
    GLib.set_prgname(APP_ID)
    print(f"VertiRec {__version__}")
    return VertiRecApp().run(None)
