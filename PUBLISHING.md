# Publishing VertiRec

VertiRec is distributed from its own signed Flatpak repository, hosted on GitHub Pages:
<https://siperal.github.io/vertirec/>. Users install it with one click in GNOME Software,
which also adds the repository, so later versions arrive as normal updates. The GNOME
runtime comes from Flathub.

| Part | Where |
| --- | --- |
| The app (`com.siperal.VertiRec`) | `gh-pages` branch → GitHub Pages; `.flatpak` bundle on each GitHub release |
| Click-effect extension (`vertirec-clicks@siperal.com`) | zip on each GitHub release (and extensions.gnome.org, if accepted) |

## One-time setup

- **Signing key**: `~/.local/share/vertirec-signing/gnupg` holds the repository's GPG key
  (`F2E3332BC932A917E57F8E4D9CEF72AC0738C056`). **Back this folder up somewhere safe.**
  If it is lost, published updates can no longer be signed with the key users already trust.
- **gh-pages worktree**: `git worktree add _pages gh-pages` (`_pages/` is ignored on `master`).
- **GitHub Pages**: repository Settings → Pages → Source: *Deploy from a branch*,
  Branch: `gh-pages`, folder `/ (root)`.
- **Tools**: `flatpak install --user flathub org.flatpak.Builder org.gnome.Sdk//51`.

## Releasing a new version

1. Bump `version` in `meson.build` and `__version__` in `vertirec/__init__.py`, and add a
   `<release>` entry to `data/com.siperal.VertiRec.metainfo.xml`.
2. Commit, tag and push:
   ```sh
   git commit -am "Release X.Y.Z"
   git tag -a vX.Y.Z -m "VertiRec X.Y.Z"
   git push origin master vX.Y.Z
   ```
3. Build, sign and update the repository (also writes `dist/VertiRec-X.Y.Z.flatpak`):
   ```sh
   build-aux/publish-flatpak-repo.sh
   git -C _pages add -A
   git -C _pages commit -m "VertiRec X.Y.Z"
   git -C _pages push origin gh-pages
   ```
4. If the extension changed: `gnome-extensions pack extension/vertirec-clicks@siperal.com --force -o dist/`
5. Create the GitHub release from the tag and attach `dist/VertiRec-X.Y.Z.flatpak` and
   `dist/vertirec-clicks@siperal.com.shell-extension.zip`.

If the GNOME runtime moves to a new GStreamer version, update the `gst-plugins-ugly` URL and
sha256 in `build-aux/flatpak/com.siperal.VertiRec.yml` to match.

## Test locally

```sh
flatpak run org.flatpak.Builder --user --install --force-clean \
    build-dir build-aux/flatpak/com.siperal.VertiRec.yml
flatpak run com.siperal.VertiRec
```

## extensions.gnome.org

Upload `dist/vertirec-clicks@siperal.com.shell-extension.zip` at
<https://extensions.gnome.org/upload/>. Their
[review guidelines](https://gjs.guide/extensions/review-guidelines/review-guidelines.html)
say AI-generated extensions are rejected, and that developers must be able to explain their
code. The README discloses that the code was written with Claude, so be ready to explain
`extension.js` if asked. Once accepted, the app's **Install…** button installs it directly.

## Flathub (later, done manually)

Flathub's [requirements](https://docs.flathub.org/docs/for-app-authors/requirements) currently say:

- **Development history**: "Applications that have only existed for a very short period of
  time will generally not be accepted."
- **Generative AI policy**: the Flathub manifest must contain no AI-generated or AI-assisted
  content, even with disclosure. AI tools must not open or automate the submission pull
  request, or write its description or review replies. AI-generated material in the app
  (here: most of the code and documentation) must be disclosed, naming the parts and
  approximate extent, and reviewers may reject based on it.

So a Flathub submission needs a manifest written by you, by hand, and a submission made by
you. The local manifest in `build-aux/flatpak/` was written with Claude and must not be
submitted to Flathub.
