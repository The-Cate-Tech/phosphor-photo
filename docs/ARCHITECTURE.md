# Architecture: now, and what has to change

## Now (0.2.0)

Python and PySide6. LibRaw decodes, numpy and OpenCV process whole images on the CPU in a
fixed order, and a JSON sidecar (`.phph`) stores the settings. It's simple, tested and right
for what it does.

Measured on a 2-core test machine: about 1.3 s for a 2560 px preview with everything switched
on, and about 15 s for a full-size 24 MP export with a LUT, curve and HSL. A desktop CPU
is quicker, but a document with ten layers would multiply that. **Layers can't be built on this.**

## The target

One edit graph per photo:

```
RAW -> develop -> [ adjustment + mask ] -> [ live object ] -> [ text ] -> screen / proof / export
```

- **Nodes, not steps.** Every node has settings and an optional mask. Changing one recomputes only what's above it.
- **Tiles.** Only the visible part is computed, at the zoom you're looking at.
- **Scene-linear, wide-gamut, 32-bit float** inside. sRGB is an output choice.
- **One mask type** for develop, layers and models.
- **The RAW develop order stays fixed.** The user can reorder layers, not the physics.

## The engine decision (gate before 0.3)

| option | for | against |
|---|---|---|
| **A. Rust + wgpu core**, called from the current Python interface | GPU on NVIDIA, AMD and Intel through Vulkan; memory-safe; the suite already uses Rust | We write every operation ourselves; more work up front |
| **B. GEGL**, the graph engine GIMP uses | A mature tiled float graph with many operations; its licence fits ours | Slower to customise; mostly CPU; ties us to its release pace |
| **C. Keep numpy, optimise** | No rewrite | Fails the targets below. Listed so nobody has to ask |

**Leaning: A**, with the current numpy pipeline kept as the reference. Each new operation must
match it within a small error, which gives the rewrite a ready-made test suite. The lean is
not a decision until both prototypes have run the same job.

**The test job:** a 24 MP RW2, develop settings, one LUT, and five masked adjustment layers.

| target | on the author's desktop (Ryzen 5900X, RTX 4070 Ti Super) |
|---|---|
| slider to screen, fit view | under 50 ms |
| the same with no GPU | under 300 ms |
| full-size export | under 5 s |
| memory for the document | under 4 GB |

If neither passes, the layered plan gets smaller. It doesn't go ahead anyway.

## Files

- **`.phph` stays** for develop-only edits, one small readable JSON file per photo. Old files must keep loading and looking the same. New fields need a version bump.
- **A layered document** gets its own file, because painted strokes and placed images don't belong in JSON. Likely a zip holding JSON plus tiles, so it can be opened and rescued with ordinary tools. Name and layout are undecided.
- **The catalogue** is SQLite and disposable. It can always be rebuilt from the sidecars.
- **XMP sidecars** carry what other programs understand: keywords, rating, label, GPS. We preserve what we don't understand.

## Models run outside the app

Model code runs in a separate helper process, started when needed. A crash or a bad model file
can't take unsaved work with it, and the helper gets no network access. See [AI-MODELS.md](AI-MODELS.md).

## Open questions

1. A or B? Decided by the prototypes.
2. Working space: linear Rec.2020 or ACEScg? Rec.2020 is the lean, for simpler matching with Phosphor Film.
3. Does the interface stay PySide6? Yes for now. The engine boundary must not assume it.
4. Which layered-document layout can be read without our app?
