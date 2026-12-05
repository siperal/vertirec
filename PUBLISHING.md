# Publishing VertiRec

On Fedora, GNOME Software lists apps from **Flathub** once the user enables
third-party repositories (offered on first start of GNOME Software). Publishing on Flathub
is the route to GNOME Software. VertiRec has two parts, and each needs its own submission:

| Part | Where | Why |
| --- | --- | --- |
| The app (`com.siperal.VertiRec`) | Flathub | What users install from GNOME Software |
| Click-effect extension (`vertirec-clicks@siperal.com`) | extensions.gnome.org | Flatpak apps cannot install GNOME Shell extensions themselves. VertiRec's **Install…** button asks GNOME Shell to fetch it from extensions.gnome.org |

The app works without the extension; only click ripples need it.

## 0. Build and test locally

```sh
flatpak run org.flatpak.Builder --user --install --force-clean \
    build-dir build-aux/flatpak/com.siperal.VertiRec.yml
flatpak run com.siperal.VertiRec

# Flathub's linter (must report no errors)
flatpak run --command=flatpak-builder-lint org.flatpak.Builder \
    manifest build-aux/flatpak/com.siperal.VertiRec.yml
```

## 1. Release on GitHub

The metainfo screenshot URL points at `master` on GitHub, so push first.

```sh
git push origin master
git tag -a v1.0.0 -m "VertiRec 1.0.0"
git push origin v1.0.0
git rev-parse v1.0.0^{commit}   # put this in build-aux/flathub/com.siperal.VertiRec.yml
```

## 2. Publish the extension on extensions.gnome.org

```sh
gnome-extensions pack extension/vertirec-clicks@siperal.com --force -o .
# -> vertirec-clicks@siperal.com.shell-extension.zip
```

Sign in at <https://extensions.gnome.org>, then upload the zip at
<https://extensions.gnome.org/upload/>. Review usually takes a few days.
Until it is approved, the app's **Install…** button opens the extension page instead.

## 3. Submit to Flathub

Follow <https://docs.flathub.org/docs/for-app-authors/submission>:

1. Fork <https://github.com/flathub/flathub> and **untick** "Copy the master branch only".
2. Create a branch from `new-pr` and add `build-aux/flathub/com.siperal.VertiRec.yml`
   at the top level (with the real `commit` from step 1).
3. Open a pull request **against `new-pr`** titled `Add com.siperal.VertiRec`.
4. Reviewers will likely ask about these points; the answers are also comments in the manifest:
   - **X11 only (`--socket=x11`)**: the recording frame must sit at absolute screen
     coordinates and know them. Wayland clients cannot do either, so this is deliberate.
   - **`--talk-name=org.gnome.Shell.Extensions`**: checks whether the companion extension
     is installed and offers to install it through GNOME Shell's own confirmation dialog.
   - **No access to `org.gnome.Shell`**: the companion extension owns
     `com.siperal.VertiRec.Clicks`, which falls under the app ID and needs no permission.
   - **Bundled x264**: the GNOME runtime has no H.264 encoder.
5. Once merged, you get write access to `github.com/flathub/com.siperal.VertiRec`.
   Future releases are pull requests there that update `tag` and `commit`.

## 4. Verify the app on Flathub

Verification adds the "verified" checkmark in GNOME Software. In the Flathub developer
portal, choose to verify `com.siperal.VertiRec`. It gives you a token to publish at:

```
https://siperal.com/.well-known/org.flathub.VerifiedApps.txt
```

## Releasing a new version

1. Bump `version` in `meson.build` and `__version__` in `vertirec/__init__.py`.
2. Add a `<release>` entry to `data/com.siperal.VertiRec.metainfo.xml`.
3. Tag it, then open a PR on `flathub/com.siperal.VertiRec` with the new tag and commit.
4. If the GNOME runtime moves to a new GStreamer version, update the
   `gst-plugins-ugly` URL and sha256 in both manifests to match.
