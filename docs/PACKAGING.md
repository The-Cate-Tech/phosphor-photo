# Packaging

**Main targets: RPM and AppImage, on Rocky Linux / RHEL 10 and Fedora.** If something works on
Ubuntu and not on Rocky, it doesn't work.

| format | state | role |
|---|---|---|
| AppImage | **released** (0.1.1) | One file, no install, any recent distro |
| RPM, el10 | planned for 0.2 | The reference package for Rocky, RHEL and Alma |
| RPM, Fedora | planned for 0.2 | Same spec file |
| Flatpak, .deb, Arch package, tarball | after those | The suite ships all of them in the end |

## Why both

The **RPM** uses the system's Qt and gets security fixes through `dnf`. The **AppImage** carries
everything, so it works where our dependencies aren't packaged, but its libraries are only as
fresh as our last release. We say that openly so people can choose.

## What Rocky 10 already has

Read from Fedora's package database on 2026-12-22. EPEL is needed.

| dependency | EPEL 10 | Fedora 44 | note |
|---|---|---|---|
| PySide6 | 6.10.1 | packaged, version not checked | enough for us (6.6+) |
| OpenCV for Python | 4.10.0 | 4.13.0 | enough (4.9+) |
| LibRaw | 0.21.3 | 0.22.3 | **older than the 0.22.2 inside our AppImage**, so newer cameras may open in one and not the other |
| Lensfun | 0.3.4 | 0.3.4 | for 0.3 |
| rawpy, qtawesome | **not confirmed** | **not confirmed** | if missing, we package them or bundle them |

## The plan for the RPM

1. One spec file for el10 and Fedora, built with `rpmbuild -ta` from the release tarball on clean Rocky 10.
2. System packages wherever they exist. Anything bundled is declared in the spec with `Provides: bundled(...)`.
3. Settle rawpy: package it against the system LibRaw, or bundle it. **The RW2 test must pass with whichever LibRaw the RPM uses.** If 0.21.3 mishandles a camera we claim, we bundle the newer one.
4. Replace qtawesome with the handful of Phosphor Icons SVGs we use, if packaging it is more trouble than it's worth. That also settles its open licence notice.
5. `%check` runs the headless tests and `--check`. Nothing is downloaded during the build.
6. Install a menu entry, icon, AppStream metadata, licence files and file associations.
7. Test on clean Rocky 10 and Fedora: install, open an RW2, export, upgrade, remove.
8. Sign the package and publish the key, so `dnf` can check it.

Getting into Fedora itself, and from there EPEL, is the long-term goal. It means passing
their review, which is one more reason to keep licences clean and patented methods out.

## Release policy

Files are built and tested on Rocky, then attached to an empty draft that GitHub makes from
the tag. GitHub doesn't build the downloads. `SHA256SUMS` covers every file.

## Models are never in a package

No package contains, recommends or fetches a model. GPU runtimes are optional.
