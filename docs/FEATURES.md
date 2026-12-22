# Feature plan: one offline photo workflow

**Nothing on this page is built unless it says so.** This is the plan for growing Phosphor
Photo from a RAW editor into a catalogue, RAW developer and layered editor that share one
history, on your own machine. The order is in [ROADMAP.md](ROADMAP.md), the engine questions
in [ARCHITECTURE.md](ARCHITECTURE.md), and the licence and patent notes in
[LICENSING.md](LICENSING.md).

It started as Dennis's feature description, "Unified Offline Photo Workflow Tool"
(December 2026). Every item from it is here, including the ones we changed or pushed back,
with the reason.

## The idea in one sentence

**One edit graph from RAW to finished picture.** A mask painted while developing is the same
live mask when you add layers, and changing white balance a week later updates everything
above it. No export between the two halves, no flattened TIFF.

That is the feature. The rest of this page supports it, and anything that would break it loses.

## Rules every feature follows

1. Originals are never written.
2. It works with no network, no account, no GPU and no AI model. Those can only add speed or tools.
3. Every edit can be changed or removed later. If a tool can't do that, it says so before you use it.
4. Metadata goes to standard XMP sidecars, so you can leave for darktable or digiKam and keep your work.
5. An old edit must look the same in a new version.

## How to read the tables

*Release* is the target, not a promise. *Later* means wanted but not scheduled. Names in
quotes are our working names; we don't use Adobe's feature names (see LICENSING.md).

## A. Catalogue

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| A1 | One catalogue: edits, hierarchical keywords, collections, flags, ratings, GPS | Finding a photo is half the job, and today the app only knows folders | SQLite as an **index**, sidecars as the truth. Lose the catalogue and it rebuilds from the files, because a corrupt database must never cost anyone their edits | 0.5 |
| A2 | Virtual copies and snapshots, linked in both views | Try a second look without a second 40 MB file | Named variants inside the edit file. A layered document refers to a variant, so both views show the same thing | 0.5 |
| A3 | Drag-and-drop nested collections that survive layered editing | Organising shouldn't break when you edit | Collections hold photo IDs, not paths. Moved files are matched again by content hash | 0.5 |
| A4 | Keywords and metadata written back automatically | Other programs should see your work | **Changed:** to XMP sidecars only, never into the RAW. Fields we don't understand are kept, and a sidecar changed by another program is merged, not overwritten | 0.5 |

## B. Develop and layers as one thing

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| B1 | Open a catalogued photo as layers with its develop history still editable | **The core idea.** Handing over a flattened TIFF is where other workflows lose their edits | The RAW and its settings become the bottom node of the document ("develop layer") | 0.7 |
| B2 | Brush, graduated and radial adjustments carry over as live masks | Repainting a mask you already made is wasted work | One mask type used everywhere, so nothing is converted. This is why masks (0.4) come before layers (0.7) | 0.7 |
| B3 | Layer work written back to the catalogue, still non-destructive | The catalogue should show the finished picture | The document is another variant of the same photo, with a rendered preview | 0.7 |
| B4 | One continuous history across both | Undo shouldn't stop at a mode switch | One journal for the document, saved with it | 0.7 |

## C. Masks and selections

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| C1 | Colour-range and luminosity masks with add, subtract, intersect | Most local edits are "the sky, but not the tree". No AI needed | A mask is a small expression tree, so each part stays editable | 0.4 |
| C2 | Edge refine: radius, smooth, contrast, shift edge | Hair is where selections fail | Guided filter first. True matting is a later step; the docs won't claim perfect hair | 0.4 |
| C3 | Range masks by colour, luminance and **depth**, in develop and on layers | Depth separates subject from background when colour can't | Depth comes from a user-loaded model and is an estimate, labelled as one. Colour and luminance need no model | 0.4, depth 0.6 |
| C4 | Object and quick selection, then refine | A click should do 90% of it | Quick select with classic methods in 0.4; click-to-select with a user-loaded model in 0.6. Both feed the same refine step | 0.4 / 0.6 |
| C5 | Density and feather editable afterwards, on layers and groups | You see the feather is wrong only after the edit | Stored as numbers, never baked in | 0.4 |

## D. Healing and filling

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| D1 | "Fill from surroundings" with structure and colour controls | Removing a sign or a power line is the most asked-for pixel job | **Patent-sensitive, see LICENSING.md.** We will not implement PatchMatch while its patents are listed as active. First route: a user-loaded inpainting model, plus classic diffusion fill for small gaps | 0.8 |
| D2 | "Move and fill" in one step | Saves select, copy, fill, blend | D1 plus a transform, so it waits for D1 | 0.8 |
| D3 | Patch tool that matches texture and light | Control over where the texture comes from | You choose the source; gradient-domain blending matches the light | 0.8 |
| D4 | Spot healing that picks its own source | Sensor dust. **RAW shooters need this most, so it comes first** | Search a small area around the spot, blend with D3's method | 0.4 |
| D5 | Healing brush with diffusion and texture controls | Heavy healing looks like plastic | Texture and colour handled separately, with a slider between them | 0.8 |
| D6 | Clone stamp: aligned or not, sample all layers, opacity, flow | Sometimes you just want to copy pixels | Strokes are stored and replayed, so they stay editable | 0.4 basic, 0.8 full |

## E. Live objects and filters

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| E1 | "Live objects" that keep their original data | Scale down, change your mind, scale up, lose nothing | Falls out of the edit graph: an object is a node with its own source | 0.7 |
| E2 | Linked objects, one source used in many documents, with local overrides | Change the logo once | Relative path plus content hash. A missing link shows the last render and says so | Later |
| E3 | Filters you can mask, reorder and adjust afterwards | Same reason as every rule above | Filters are nodes. Reordering applies to layers; the RAW develop order stays fixed so sliders always mean the same thing | 0.7 |
| E4 | Non-destructive crop, perspective and warp | You always crop too tight | Crop and straighten in **0.2**, perspective in 0.3, free warp later | 0.2 / 0.3 / Later |
| E5 | "Layer states": saved visibility, position and style | Show a client three versions from one file | A named set of overrides on the document | 0.9 |

## F. Adjustment layers, styles and blending

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| F1 | Live adjustment layers: curves, levels, hue/saturation, selective colour, black and white, gradient map | The daily tools of layered editing | The develop tools already are these. They become nodes with a mask | 0.7 |
| F2 | Layer styles: shadow, glow, bevel, stroke, gradient | Needed for text and graphics, rarely for photographs | **Pushed back.** Design features, not photo features. Shadow and stroke first | 0.9 |
| F3 | Blend modes, and blending only some channels | Dodge and burn, grain and textures all depend on it | Standard published formulas; per-channel switches; linear or display-space choice shown to the user | 0.7 |
| F4 | Clipping masks and nested groups that stay quick on big files | Slow layers don't get used | Tiles, so only what changed is recomputed. Has a measured target in ARCHITECTURE.md | 0.7 |

## G. Colour management and print

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| G1 | Soft-proof with printer profiles, all four intents, black-point compensation | See the print before paying for it | LittleCMS does the maths. You supply the profile. **Moved up**, because it needs only a colour-managed pipeline, not layers | 0.3 |
| G2 | CMYK conversion with black generation and plate preview | Real print shops ask for it | **Honest limit:** black generation is normally built into the ICC profile. Controls we expose need profile-building tools, so conversion and plate preview come first, custom UCR/GCR later | 1.0 / Later |
| G3 | Colour-range selection in Lab | Print-critical colours don't sort well in RGB | C1 with a different distance measure | 0.4 |
| G4 | Print layout: margins, cells, captions, live proof | Contact sheets and gallery prints | Export a print-ready PDF first; direct printing through the system dialog after | 1.0 |

## H. RAW developing

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| H1 | Camera-matching and dual-illuminant profiles | "Make it look like the camera's JPEG" is the first complaint about every RAW tool | We can't ship Adobe's or a manufacturer's profiles. Read DCP files **you** already have; ship only profiles we measured ourselves, starting with the Lumix S5IIX. A look matched to the camera's embedded JPEG is worth trying | 0.3 |
| H2 | Lens corrections from a local database | Distortion and vignetting are solved problems | Lensfun, on Fedora and in EPEL 10 already. **Anamorphic lenses are thinly covered anywhere**, so we want our own measured ones | 0.3 |
| H3 | Local brushes limited by colour or luminance | Paint loosely, let the mask be exact | C1 applied to a brush | 0.4 |
| H4 | Graduated and radial filters combined with range masks | Darken the sky, leave the steeple | Same mask tree | 0.4 |
| H5 | Noise reduction and sharpening that split luminance and colour, with edge masks | Colour noise is ugly, luminance noise is often fine | The split exists **today**. The edge mask is new | 0.4 |

## I. Precision retouching

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| I1 | "Perspective clone" on planes you define once | Clone along a wall or a floor | Plane saved in the document. Patent check first | Later |
| I2 | Dodge, burn and sponge by tonal range, protecting tones | The darkroom skill, and it belongs in this app | Painted onto its own live node, never into the pixels | 0.8 |
| I3 | Frequency separation that behaves predictably | Skin retouching standard | A one-click setup that splits and recombines exactly, with a test proving it | 0.8 |

## J. Automation

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| J1 | "Recipes": recorded steps, replayed exactly | Same ten steps on 400 wedding photos | Records operations, not mouse clicks, so it survives interface changes. Same word and idea as Phosphor Convert | 0.9 |
| J2 | Conditional recipes and folder batches | "If portrait, use this crop" | Command line first (`phosphor-photo --recipe`), then a drop target | 0.9 |
| J3 | Batches that mix develop and layer work and write to the catalogue | The point of having one app | Plain batch export comes much earlier, in **0.3** | 0.9 |

## K. Text and vectors

| ID | Feature | Why | How we'd do it, and what we changed | Release |
|---|---|---|---|---|
| K1 | Paragraph and character styles, OpenType, baseline shift | Captions, posters, thumbnails | Simple live text in 0.9, full styles later. Optical kerning is its own research problem and isn't promised | 0.9 / Later |
| K2 | Text on a path and warped text, still editable | Posters and logos | **Pushed back.** A design tool's job | Later |
| K3 | True vector shapes with boolean operations | Resolution independent | **Pushed back.** Import SVG as a live object first and let Inkscape be Inkscape | Later |

## L. Ours, not in the original description

| ID | Feature | Why | State |
|---|---|---|---|
| L1 | Panasonic V-Log / V-Gamut stills | Log stills are awkward nearly everywhere, and hybrid shooters have them | **Released in 0.1.0's code, first downloadable in 0.1.1.** Still to be tried on a real V-Log photo |
| L2 | Anamorphic desqueeze for full-frame and S35 lenses, any factor to 2.5× | Oddball lenses are the author's daily gear | **On `main`.** First download that has it: the next release |
| L3 | Colour that matches Phosphor Film: same LUTs, same V-Log, same lens settings | Stills and footage from one shoot should match | 0.3 onward |
| L4 | Plain-language commands from a local model ("warm the skin, leave the sky") | Lowers the barrier without hiding the controls | 0.6. The model proposes slider values; you see a preview and accept. See [AI-MODELS.md](AI-MODELS.md) |
| L5 | First-class RPM and AppImage, tested on Rocky | Rocky, RHEL and Fedora are usually an afterthought | AppImage **released**. RPM in 0.2 |

## What we won't do

- No cloud processing, account, subscription or telemetry, ever.
- No model bundled or fetched silently.
- No PSD round-trip promise. Import of simple PSD files may come; claiming full support would be false.
- No video timeline. That is [Phosphor Film](https://github.com/The-Cate-Tech/phosphor-film).
