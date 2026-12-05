#!/bin/sh
# Installs VertiRec for the current user (no root needed).
set -e
SRC="$(cd "$(dirname "$0")" && pwd)"
DEST="$HOME/.local/share/vertirec"
UUID="vertirec-clicks@vertirec.github.io"
EXT_DIR="$HOME/.local/share/gnome-shell/extensions/$UUID"

echo "Checking dependencies…"
missing=""
python3 -c "import gi; gi.require_version('Gtk','3.0'); gi.require_version('Gst','1.0'); gi.require_version('Xdp','1.0')" 2>/dev/null \
    || missing="$missing python3-gobject gtk3 libportal"
for el in pipewiresrc videocrop x264enc mp4mux h264parse; do
    gst-inspect-1.0 "$el" >/dev/null 2>&1 || missing="$missing gst:$el"
done
if [ -n "$missing" ]; then
    echo "Missing:$missing"
    echo "Install with: sudo dnf install python3-gobject gtk3 libportal libportal-gtk3 \\"
    echo "    gstreamer1-plugins-good gstreamer1-plugins-bad-free pipewire-gstreamer \\"
    echo "    gstreamer1-plugins-ugly   (x264enc; from RPM Fusion on Fedora)"
    exit 1
fi

echo "Installing app to $DEST"
rm -rf "$DEST"
mkdir -p "$DEST" "$HOME/.local/bin" "$HOME/.local/share/applications"
cp -r "$SRC/vertirec" "$SRC/bin" "$DEST/"
find "$DEST" -name __pycache__ -prune -exec rm -rf {} +
ln -sf "$DEST/bin/vertirec" "$HOME/.local/bin/vertirec"
sed "s|@BIN@|$DEST/bin/vertirec|" "$SRC/data/io.github.vertirec.desktop" \
    > "$HOME/.local/share/applications/io.github.vertirec.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

echo "Installing click-effect GNOME Shell extension"
rm -rf "$EXT_DIR"
mkdir -p "$EXT_DIR"
cp "$SRC/extension/$UUID/"* "$EXT_DIR/"
gnome-extensions enable "$UUID" 2>/dev/null || true
# Also make sure it is in the enabled list for the next login.
enabled="$(gsettings get org.gnome.shell enabled-extensions)"
case "$enabled" in
    *"$UUID"*) ;;
    "@as []") gsettings set org.gnome.shell enabled-extensions "['$UUID']" ;;
    *) gsettings set org.gnome.shell enabled-extensions "${enabled%]}, '$UUID']" ;;
esac

echo
echo "Done. Start VertiRec from the app grid or run: vertirec"
if ! gdbus call --session --dest org.gnome.Shell --object-path /io/github/vertirec/Clicks \
        --method io.github.vertirec.Clicks.Ping >/dev/null 2>&1; then
    echo "NOTE: log out and back in once so GNOME Shell loads the click-effect extension."
fi
