# Privacy

Phosphor Photo makes no network connections: no telemetry, no update check, no model
download. It reads the photos you open and writes only: `.phph` sidecars beside edited
photos, copies of LUTs you import (`~/.local/share/phosphor-photo/luts/`), lenses you save (`lenses.json` beside them), your exports,
and window settings. `install.sh` downloads Python packages from PyPI once, at install time.

Exports copy the camera's EXIF (which can contain GPS) if exiftool is installed; check
before publishing. A "strip metadata" option is planned for 0.2.

## When the planned features arrive

- **Catalogue:** a local database of what's in your photos, including GPS. It stays on your machine, readable only by your user, and can be deleted and rebuilt.
- **Models:** run on your machine in a helper process with no network access. Photo never downloads one.
- **Phosphor connection:** a local socket only your user can open, **off by default**. If you use a language model server, only an address on your own machine is accepted.
- **Generated content:** exports will be able to record that a generative tool was used.
- **Still never:** telemetry, crash reports, accounts, cloud processing, update checks.

This will be tested, not just promised: the main flows will run with networking switched off.
