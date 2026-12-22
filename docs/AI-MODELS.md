# Local models (planned, not built)

**You bring the model, your machine runs it, nothing leaves.** Nothing is bundled or
downloaded for you, and every part of the editor works without one.

## Two different jobs

**1. Picture models** make a mask, a depth map, a cleaner image or a fill.

**2. Language models** turn "warm the skin, leave the sky" into proposed slider values, draft
keywords and explain a tool. They never touch pixels.

Both follow the suite rule: **facts and pixels come from code, words come from the model.** A
model proposes, you see a preview, you accept, and it lands in the history as an ordinary edit
you can change. Results made by a model are labelled as such.

## Formats: GGUF first

| format | use | why |
|---|---|---|
| **GGUF** | first choice, both jobs | The suite already standardises on it, so one models folder can serve Phosphor and Photo. It holds weights and metadata, not code. Smaller versions fit smaller cards |
| **ONNX** | second, for tasks with no GGUF version | darktable's local denoise and upscale models use it, for example. External data files outside the model's folder and custom operator libraries are refused |
| **safetensors** | only where a runtime needs a companion file | Weights only |
| `.pt` `.pth` `.ckpt` pickle | **never** | Loading one can run code on your machine. Refused even though some runtimes would accept it |

*This changes the first plan, which was ONNX only.* GGUF runtimes for vision models have since
become practical, and one format across the suite is simpler for users. ONNX stays because
we haven't found a GGUF photo denoiser to replace it.

A safe format isn't the same as a safe file: the program that parses it can have bugs. So
models run in a **separate helper process with no network**, and size and shape are checked first.

## Runtimes to evaluate

| runtime | licence | what it covers |
|---|---|---|
| [vision.cpp](https://github.com/Acly/vision.cpp) | MIT | GGUF models for click-to-select (MobileSAM), background (BiRefNet), depth (Depth Anything), inpainting (MI-GAN), upscaling (ESRGAN). CPU and Vulkan |
| [stable-diffusion.cpp](https://github.com/leejet/stable-diffusion.cpp) | MIT | Larger generative edit models as GGUF. CPU, CUDA, Vulkan and more |
| llama.cpp server, or a running Phosphor | MIT / GPL-3.0-or-later | Language models |
| ONNX Runtime | MIT | The ONNX route |

Vulkan matters here: one build serves NVIDIA, AMD and Intel, with no CUDA to install.

## Tasks, in order

| order | task | feature | plain fallback with no model |
|---|---|---|---|
| 1 | Click to select a subject | C4 | quick select, brush |
| 2 | Background mask | C4 | range masks |
| 3 | Depth mask | C3 | graduated and radial masks |
| 4 | Denoise | H5 | current noise reduction |
| 5 | Upscale | - | ordinary resize |
| 6 | Plain-language edits, keyword drafts | L4 | the sliders |
| 7 | Small-area fill | D1 | clone and heal |
| 8 | Generative edits | D1 | none, and it's optional. Last on purpose |

Masks come first because the result is a **mask you can fix**, not pixels you must trust.
Generative fill comes last because it invents content. When it arrives, exports can record
that it was used.

## The model card

Each model gets a small JSON file beside it: task, input size and channels, colour space and
range, scale, tile size and overlap, file hash, **licence and whether commercial use is
allowed**. Photo shows the licence before first use. If it isn't known, it says "unknown"
rather than guessing.

That matters, because licences differ **inside** a family:

| model | licence as published | paid work? |
|---|---|---|
| BiRefNet (GGUF conversion) | MIT | yes |
| MobileSAM | Apache-2.0 | yes |
| Depth Anything V2 **Small** | Apache-2.0 | yes |
| Depth Anything V2 **Base, Large** | CC-BY-NC-4.0 | **no** |
| FLUX.2 klein **4B** | Apache-2.0 | yes |
| FLUX.2 klein **9B** | FLUX Non-Commercial | **no** |

Read on 2026-12-22 from the publishers' pages or model cards. Check again before relying on one.

## Hardware

- Mask models should run on a CPU, slowly, and well on any Vulkan GPU.
- FLUX.2 klein 4B's publisher quotes about 13 GB of video memory. Smaller GGUF versions need less, at some cost in quality.
- Large photos are processed in overlapping tiles, so 24 MP works on ordinary cards.
- If a job won't fit, Photo says so first instead of crashing halfway.

## Talking to Phosphor

Off by default. JSON lines over a local Unix socket that only your user can open, as in the
rest of the suite. Tools offered: describe the current settings, propose settings, propose a
mask, propose keywords. **Not offered:** delete, export, overwrite, open another folder, or
accept its own proposal.

## Not shipped by this project

Models, CUDA, TensorRT, or any vendor's runtime with terms that forbid it.
