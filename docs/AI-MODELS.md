# AI models (planned, not built)

Design for the GPU features, so the first implementation doesn't paint us into a corner.

- **You supply the models.** Nothing is bundled or downloaded. Their licences stay with their authors.
- **Formats: `.onnx` and `.safetensors` only. Never pickle** (`.pt`/`.pth`/`.ckpt`), which can execute code on load.
- **Runtime: ONNX Runtime**, with execution providers chosen by what's installed (CUDA, TensorRT, ROCm, OpenVINO, else CPU), so it isn't NVIDIA-only.
- **A model manifest** (a small JSON beside each model): task (denoise / upscale / mask), input channels, bit depth, colour space, tile size and overlap, scale factor, licence note.
- **Tiled inference** with overlap blending, so 24 MP+ images fit in GPU memory.
- **The editor works without a GPU.** Only the AI features need one.
- **Order of work:** denoise, upscale, then subject masks.
- CUDA / TensorRT libraries are never redistributed by this project.
