# VertiRec

A vertical (9:16) screen recorder for Instagram Reels on GNOME (Wayland).

- A draggable 9:16 frame on screen shows exactly what will be recorded.
- The output is **1080×1920 H.264 (High) MP4, yuv420p, 30 or 60 fps constant frame rate**, with no audio track.
- Recording stops automatically at the Instagram limit you choose: 90 s, 3 min (default) or 20 min (upload maximum).
- The mouse pointer is recorded, and every click shows a ripple (amber = left, green = middle, blue = right).
- You can move the frame while recording, and the recorded area follows it.

## Install

**With GNOME Software (Flatpak):** open <https://siperal.github.io/vertirec/> and press
**Install**. This adds VertiRec's signed Flatpak repository, so updates arrive through
GNOME Software. Or in a terminal:

```sh
flatpak install --user https://siperal.github.io/vertirec/com.siperal.VertiRec.flatpakref
```

Each [GitHub release](https://github.com/siperal/vertirec/releases) also has a `.flatpak`
file that installs the same way.

For click ripples, install the *VertiRec Click Effects* extension from the release's
`.shell-extension.zip` (`gnome-extensions install <zip>`, then log out and back in once).

**From source, without Flatpak:**

```sh
./install.sh
```

This installs the app to `~/.local/share/vertirec`, adds `vertirec` to `~/.local/bin`,
adds a launcher to the app grid, and installs the click-effect extension.
**Log out and back in once** so GNOME Shell loads the extension.

To run straight from the checkout: `./bin/vertirec`

Requirements (standard on Fedora Workstation):
`python3-gobject gtk3 libportal pipewire-gstreamer gstreamer1-plugins-good gstreamer1-plugins-bad-free`,
plus an H.264 encoder. VertiRec picks the first available of x264 (`gstreamer1-plugins-ugly`
from RPM Fusion; best quality), OpenH264 (`gstreamer1-plugin-openh264`), VA-API or NVENC.

**Flatpak build:** see [PUBLISHING.md](PUBLISHING.md).

## Use

1. Drag the frame's **top bar** to move it. To resize, scroll on the bar or drag the **bottom-right grip**.
   The inside of the frame is click-through, so you can keep working in it.
2. Press the **red button** on the frame, **Record** in the control window, or **Ctrl+R**.
3. The first time, GNOME asks which screen to share. Pick the monitor the frame is on.
   VertiRec remembers the choice, so later recordings start without the dialog.
4. Press the button again to stop. Videos are saved to `~/Videos/VertiRec/` (you can change this).

The video is always scaled to 1080×1920, so a taller frame gives a sharper result.
The frame's border and bars sit *outside* the recorded area and never appear in the video.

## How it works

| Part | Why |
| --- | --- |
| Frame window runs through XWayland | Native Wayland apps cannot know or set their position on screen |
| xdg-desktop-portal ScreenCast → PipeWire → GStreamer | The only supported way to capture the screen on GNOME Wayland |
| `videocrop` updated on every frame | The frame can be moved during recording |
| GNOME Shell extension for clicks | Wayland apps cannot see global clicks; the extension draws ripples on the shell stage, so they show up in the screen cast. It is idle unless VertiRec is recording. |

## Compatibility

VertiRec and its click-effect extension have been **tested only on GNOME 51** (Fedora 45,
Wayland session). The extension declares GNOME 45–51 because it only uses APIs that exist
since GNOME 45, but those older versions have not been tested. Bug reports are welcome
in [GitHub issues](https://github.com/siperal/vertirec/issues).

## Privacy and security

- VertiRec records only the area inside the frame, and only after you grant screen sharing
  through GNOME's own permission dialog. Nothing is uploaded anywhere; videos stay in the
  folder you choose.
- The click-effect extension never records anything. It only reads the mouse button state
  while VertiRec is recording, and draws ripples. Its D-Bus interface (`Start`, `Stop`,
  `Ping`) returns no data.
- The Flatpak has no network access. It can only write to `~/Videos/VertiRec`, or to a folder
  you pick in the file chooser.

## Files

- `vertirec/app.py`: control window and recording flow
- `vertirec/frame.py`: the draggable 9:16 frame
- `vertirec/recorder.py`: portal + GStreamer capture pipeline
- `vertirec/clicks.py`: D-Bus client for the click-effect extension
- `extension/vertirec-clicks@siperal.com/`: the GNOME Shell extension
- `vertirec/i18n.py`: English and Turkish UI text
- `data/`: desktop entry, AppStream metainfo, icons, store screenshot
- `meson.build`: install rules (used by the Flatpak build)
- `build-aux/flatpak/`: Flatpak manifest; `build-aux/publish-flatpak-repo.sh`: builds and signs the self-hosted repository

## Credits

Created by [Siperal](https://www.siperal.com). The code was written with
[Claude](https://claude.com/claude-code), Anthropic's AI coding assistant, under Siperal's
direction and review.

## License

GPL-3.0-or-later. See [LICENSE](LICENSE).
