#!/bin/sh
# SPDX-License-Identifier: GPL-3.0-or-later
#
# Build VertiRec and publish it to the self-hosted Flatpak repository that is
# served by GitHub Pages from the gh-pages branch.
#
#   build-aux/publish-flatpak-repo.sh          # build, sign, update _pages/
#   (then commit and push _pages/, see PUBLISHING.md)
#
# Also writes dist/VertiRec-<version>.flatpak for the GitHub release.
#
# Environment overrides:
#   VERTIREC_GNUPGHOME   signing keyring (default ~/.local/share/vertirec-signing/gnupg)
#   VERTIREC_PAGES_URL   public URL of the site (default https://siperal.github.io/vertirec)
set -eu
: "${HOME:?HOME is not set}"

SRC="$(cd "$(dirname "$0")/.." && pwd)"
PAGES="$SRC/_pages"
GNUPGHOME_REPO="${VERTIREC_GNUPGHOME:-$HOME/.local/share/vertirec-signing/gnupg}"
BASE_URL="${VERTIREC_PAGES_URL:-https://siperal.github.io/vertirec}"
APP_ID=com.siperal.VertiRec
BRANCH=stable
FLATHUB_REPO=https://dl.flathub.org/repo/flathub.flatpakrepo
VERSION="$(sed -n 's/^__version__ = "\(.*\)"$/\1/p' "$SRC/vertirec/__init__.py")"

KEY_ID="$(gpg --homedir "$GNUPGHOME_REPO" --list-secret-keys --with-colons 2>/dev/null \
          | awk -F: '/^fpr/ {print $10; exit}')"
if [ -z "$KEY_ID" ]; then
    echo "No signing key found in $GNUPGHOME_REPO (see PUBLISHING.md)." >&2
    exit 1
fi
if [ ! -e "$PAGES/.git" ]; then
    echo "Missing $PAGES. Create it with: git worktree add _pages gh-pages" >&2
    exit 1
fi
if [ -n "$(git -C "$SRC" status --porcelain -- vertirec data meson.build bin)" ]; then
    echo "Commit your changes first: the published build must match a commit." >&2
    exit 1
fi

echo "== Building VertiRec $VERSION ($(git -C "$SRC" rev-parse --short HEAD))"
flatpak run org.flatpak.Builder --user --force-clean --default-branch="$BRANCH" \
    --repo="$PAGES/repo" --state-dir="$SRC/.flatpak-builder" \
    "$SRC/build-dir" "$SRC/build-aux/flatpak/$APP_ID.yml"

echo "== Signing"
for ref in $(flatpak repo --branches "$PAGES/repo" | awk '/^app\/|^runtime\// {print $1}'); do
    name="$(echo "$ref" | cut -d/ -f2)"
    arch="$(echo "$ref" | cut -d/ -f3)"
    branch="$(echo "$ref" | cut -d/ -f4)"
    kind=""
    case "$ref" in runtime/*) kind="--runtime" ;; esac
    flatpak build-sign $kind --arch="$arch" --gpg-sign="$KEY_ID" --gpg-homedir="$GNUPGHOME_REPO" \
        "$PAGES/repo" "$name" "$branch"
done
flatpak build-update-repo --gpg-sign="$KEY_ID" --gpg-homedir="$GNUPGHOME_REPO" \
    --title="VertiRec" --default-branch="$BRANCH" \
    --generate-static-deltas --prune --prune-depth=5 \
    "$PAGES/repo"

echo "== Writing install files"
GPGKEY="$(gpg --homedir "$GNUPGHOME_REPO" --export "$KEY_ID" | base64 -w0)"
gpg --homedir "$GNUPGHOME_REPO" --export "$KEY_ID" > "$PAGES/vertirec.gpg"

cat > "$PAGES/vertirec.flatpakrepo" <<EOF
[Flatpak Repo]
Title=VertiRec
Url=$BASE_URL/repo/
Homepage=https://github.com/siperal/vertirec
Comment=Vertical screen recorder for GNOME, by Siperal
GPGKey=$GPGKEY
EOF

cat > "$PAGES/$APP_ID.flatpakref" <<EOF
[Flatpak Ref]
Name=$APP_ID
Branch=$BRANCH
Title=VertiRec
Url=$BASE_URL/repo/
SuggestRemoteName=vertirec
Homepage=https://github.com/siperal/vertirec
RuntimeRepo=$FLATHUB_REPO
IsRuntime=false
GPGKey=$GPGKEY
EOF

# GitHub Pages must serve the repo as plain files.
touch "$PAGES/.nojekyll"
cp "$SRC/data/icons/hicolor/scalable/apps/$APP_ID.svg" "$PAGES/icon.svg"
sed -e "s|@VERSION@|$VERSION|g" -e "s|@APP_ID@|$APP_ID|g" -e "s|@BASE_URL@|$BASE_URL|g" \
    "$SRC/build-aux/pages-index.html.in" > "$PAGES/index.html"

echo "== Writing release bundle"
mkdir -p "$SRC/dist"
flatpak build-bundle --runtime-repo="$FLATHUB_REPO" --repo-url="$BASE_URL/repo/" \
    --gpg-keys="$PAGES/vertirec.gpg" \
    --gpg-sign="$KEY_ID" --gpg-homedir="$GNUPGHOME_REPO" \
    "$PAGES/repo" "$SRC/dist/VertiRec-$VERSION.flatpak" "$APP_ID" "$BRANCH"

echo
echo "Done: VertiRec $VERSION is in $PAGES and dist/VertiRec-$VERSION.flatpak"
echo "Publish with: git -C _pages add -A && git -C _pages commit -m 'VertiRec $VERSION' && git -C _pages push origin gh-pages"
