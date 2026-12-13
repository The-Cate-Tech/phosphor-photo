# Licensing

Phosphor Photo is **GPL-3.0-or-later**, copyright Dennis Godowsky. Every dependency is
listed in [THIRD-PARTY.md](../THIRD-PARTY.md) with the version and licence read from the
installed package. This is a careful reading, not legal advice.

- **Why GPL-3.0-or-later (and not GPL-2.0):** Apache-2.0 (OpenCV) is compatible with GPL-3 but not GPL-2, and Qt is used under LGPL-3.
- **Qt / PySide6** is offered as LGPL-3.0, GPL-2.0 or GPL-3.0. We use it under LGPL-3.0 and are GPL-3.0 ourselves, which is fine.
- **LibRaw** (inside rawpy) is LGPL-2.1 / CDDL-1.0, dynamically linked; fine. Its GPL demosaic packs are not included, so we don't take on their terms.
- **Names and logo** are not covered by the GPL: see [TRADEMARKS.md](../TRADEMARKS.md).
- **Phosphor Icons** (MIT) supplies the buttons' glyphs via qtawesome. It's an unrelated project that happens to share a word with our brand.
- **AI models** are the user's to supply and are never shipped. Their licences are their authors' business.
- **CUDA / TensorRT** are never redistributed by this project.

Open items before a public release are at the bottom of THIRD-PARTY.md.
