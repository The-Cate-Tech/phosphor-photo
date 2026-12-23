# Licensing

Phosphor Photo is **GPL-3.0-or-later**, copyright Dennis Godowsky. Every dependency is
listed in [THIRD-PARTY.md](../THIRD-PARTY.md) with the version and licence read from the
installed package. This is a careful reading, not legal advice.

- **Why GPL-3.0-or-later (and not GPL-2.0):** Apache-2.0 (OpenCV) is compatible with GPL-3 but not GPL-2, and Qt is used under LGPL-3.
- **Qt / PySide6** is offered as LGPL-3.0, GPL-2.0 or GPL-3.0. We use it under LGPL-3.0 and are GPL-3.0 ourselves, which is fine.
- **LibRaw** (inside rawpy) is LGPL-2.1 / CDDL-1.0, dynamically linked; fine. Its GPL demosaic packs are not included, so we don't take on their terms.
- **Names and logo** are not covered by the GPL: see [TRADEMARKS.md](../TRADEMARKS.md).
- **Phosphor Icons** (MIT) supplies the buttons' glyphs, as SVG files with their licence. It's an unrelated project that happens to share a word with our brand.
- **AI models** are the user's to supply and are never shipped. Their licences are their authors' business.
- **CUDA / TensorRT** are never redistributed by this project.

Open items are at the bottom of THIRD-PARTY.md.

## Rules for the planned features

These apply to everything in [FEATURES.md](FEATURES.md). **Nothing below has been adopted yet.**
Entries marked *confirm* come from general knowledge of the project and must be read from its
own licence file before we depend on it.

1. **Read the licence file first**, record the version, then add it to THIRD-PARTY.md in the same commit.
2. **Allowed in the app:** GPL-3.0-compatible licences only (MIT, BSD, ISC, zlib, Apache-2.0, MPL-2.0, LGPL, GPL-3.0, and GPL-2.0 only when it says "or later").
3. **Not allowed in the app:** GPL-2.0-only, non-commercial, no-derivatives, "ethical use" or unclear terms.
4. **AGPL code stays out.** RapidRAW is AGPL-3.0. Mixing it in would put its network terms on the combined program. We may look at what it does as users; we don't copy its code or shaders.
5. **Ideas may be learned from GPL-3.0-compatible projects, and code may be reused** with its copyright notice kept and its origin written in the file.
6. **Sample photos, LUTs, fonts and profiles have licences too.** Nothing goes in the repo without one.

### By feature

| for | candidate | licence | how we'd use it |
|---|---|---|---|
| Lens corrections (H2) | Lensfun library | LGPL-3.0 | linked dynamically |
| | Lensfun database | **CC BY-SA 3.0** | shipped as separate data with credit. If we correct entries, our changes carry the same licence, and we send them upstream |
| Colour management (G1, G2) | LittleCMS core | MIT (*confirm*) | linked. Its optional fast plug-ins have different terms; check before use |
| Engine option A | wgpu | MIT or Apache-2.0 (*confirm*) | linked |
| Engine option B | GEGL, babl | LGPL-3.0-or-later (*confirm*) | linked |
| Catalogue (A1) | SQLite | public domain (*confirm*) | linked |
| Metadata (A4) | exiv2 | GPL-2.0-or-later (*confirm*) | linked; "or later" is what makes it compatible |
| Text (K1) | Qt, HarfBuzz | LGPL-3.0 / MIT (*confirm*) | through Qt. Fonts are the user's own |
| Models | vision.cpp, stable-diffusion.cpp | MIT | separate helper process |
| | ONNX Runtime | MIT (*confirm*) | separate helper process |
| Better demosaic | LibRaw GPL packs | *confirm which versions* | only if GPL-3.0-compatible |

### Camera and printer profiles

- **We don't ship Adobe's DCP or LCP profiles, or a camera maker's.** We found no permission to. Photo can read ones already on your machine.
- **Printer and paper profiles** come from you or your print shop.
- **A stock CMYK profile** ships only if its licence clearly allows redistribution. Otherwise you choose one.
- **Profiles we measure ourselves** can be shipped under our own licence.

### Models

Never shipped, so their terms stay between you and the author. But Photo **shows the licence
and whether paid work is allowed** before first use, because it varies inside one family. See
the table in [AI-MODELS.md](AI-MODELS.md).

## Patents

Copyright licences and patents are separate problems. Free code can still use a patented method.

**Filling from surroundings (D1, D2) is the known risk.** Adobe holds a family of patents on
matching patches between image regions, the method published as PatchMatch.
[US 8,285,055](https://patents.google.com/patent/US8285055B1/en) is listed by Google Patents
with an adjusted expiry of **9 April 2031**, and Adobe has filed later ones on content-aware
fill itself. Google says those dates aren't a legal analysis.

So:

- **No PatchMatch, and no copy of Adobe's sampling-region or preview methods**, until the patents expire or a lawyer clears it.
- First route: a user-loaded inpainting model, plus classic diffusion fill. This **lowers** the risk; it doesn't prove there is none.
- **D1, D2, D3, D5 and I1 each need a patent check before code is written**, recorded in DECISIONS.md.
- Contributors must not paste in an implementation from a paper without saying which paper.

This also protects the packaging goal. Red Hat and Fedora are careful about patents, and one
risky filter could keep the whole app out of Fedora.

## Names

Feature names are other companies' property more often than people think. We don't use
"Photoshop", "Lightroom", "Content-Aware" or "Smart Object" as names in the interface. Docs may
mention them to compare, and only accurately.

| common name | ours |
|---|---|
| Content-aware fill / move | Fill from surroundings / Move and fill |
| Smart object, smart filter | Live object, live filter |
| Layer comps | Layer states |
| Actions, droplets | Recipes, drop targets |
| Vanishing Point | Perspective clone |

We also don't copy another program's icons, layout or wording.

**Not legal advice.** Before money changes hands, or before Fedora or Red Hat review, have a
lawyer read this page.
