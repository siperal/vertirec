# VertiRec

A vertical (9:16) screen recorder for Instagram Reels on GNOME (Wayland).

- A draggable 9:16 frame on screen shows exactly what will be recorded.
- The output is **1080×1920 H.264 (High) MP4, yuv420p, 30 or 60 fps constant frame rate**, with no audio track.
- Recording stops automatically at the Instagram limit you choose: 90 s, 3 min (default) or 20 min (upload maximum).
- The mouse pointer is recorded, and every click shows a ripple (amber = left, green = middle, blue = right).
- You can move the frame while recording, and the recorded area follows it.

## Install

```sh
./install.sh
```

This installs the app to `~/.local/share/vertirec`, adds `vertirec` to `~/.local/bin`,
adds a launcher to the app grid, and installs the **VertiRec Click Effects** GNOME Shell extension.
**Log out and back in once** so GNOME Shell loads the extension. It's only needed for click ripples.

To run without installing: `./bin/vertirec`

Requirements (already present on a standard Fedora Workstation + RPM Fusion):
`python3-gobject gtk3 libportal pipewire-gstreamer gstreamer1-plugins-good gstreamer1-plugins-bad-free gstreamer1-plugins-ugly` (x264).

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

## Files

- `vertirec/app.py`: control window and recording flow
- `vertirec/frame.py`: the draggable 9:16 frame
- `vertirec/recorder.py`: portal + GStreamer capture pipeline
- `vertirec/clicks.py`: D-Bus client for the click-effect extension
- `extension/vertirec-clicks@vertirec.github.io/`: the GNOME Shell extension
