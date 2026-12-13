# Privacy

Phosphor Photo makes no network connections: no telemetry, no update check, no model
download. It reads the photos you open and writes only: `.phph` sidecars beside edited
photos, copies of LUTs you import (`~/.local/share/phosphor-photo/luts/`), your exports,
and window settings. `install.sh` downloads Python packages from PyPI once, at install time.

Exports copy the camera's EXIF (which can contain GPS) if exiftool is installed; check
before publishing. A "strip metadata" option is planned.
