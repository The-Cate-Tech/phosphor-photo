# Packaging

**Main targets: RPM and AppImage, on Rocky Linux / RHEL 10 and Fedora.** If something works on
Ubuntu and not on Rocky, it doesn't work.

| format | state | role |
|---|---|---|
| RPM | **0.2.0** | The one that counts: installs and updates through GNOME Software and `dnf` from the Phosphor repository |
| AppImage | since 0.1.1 | One file for other distributions |
| Source tarball | since 0.1.1 | |
| .deb, Arch package, Flatpak | not made yet | The suite ships them in the end |

## The rule

An app isn't done until `sudo dnf install phosphor-photo` works on a standard Rocky 10 with only
BaseOS, AppStream and the Phosphor repository. EPEL can't be assumed, so nothing in it can be required.

## What the RPM carries, and why

PySide6, OpenCV, LibRaw and Pillow are all in EPEL on Rocky 10, and rawpy isn't packaged at all. So
the package brings its own, in `/usr/lib64/phosphor-photo`, invisible to other programs. Phosphor
Calculator does the same.

- The first plan was the system's libraries. It built and nearly passed on Rocky 10.3, and failed the
  rule: a standard Rocky couldn't have installed it.
- **The price:** `dnf` doesn't patch what we carry. When Qt, LibRaw or Python has a security fix, we have
  to release. LibRaw matters most, because it reads files from strangers.
- **OpenCV is compiled here** with only what we use (resize, blur, colour, PNG, TIFF). The PyPI wheel
  carries FFmpeg, OpenSSL 1.1 (expired) and Intel IPP, which is closed source.
- Everything is pinned with SHA-256 in `scripts/pins.sh` and `packaging/bundle-requirements.txt`.
  `scripts/fetch-vendor.sh` is the only step that downloads. `rpmbuild` works offline.
- exiftool is recommended, not required, because it is in EPEL.

## Building

```bash
bash build-aux/setup-build-deps.sh
bash scripts/make-tarballs.sh
rpmbuild -ta dist/phosphor-photo-0.2.0-vendored.tar
bash scripts/build-appimage.sh
```

`phosphor-release phosphor-photo` does all of it, with the tests, on Petra.

## Release policy

Files are built and tested on Rocky, then attached to an empty draft that GitHub makes from
the tag. GitHub doesn't build the downloads. `SHA256SUMS` covers every file.

## Models are never in a package

No package contains, recommends or fetches a model. GPU runtimes are optional.
