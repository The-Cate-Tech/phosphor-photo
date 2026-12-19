# Roadmap

Roughly in the order they'd be useful. Nothing here is promised.

1. **Crop and straighten.** The most obvious gap.
2. **Real-Rocky install testing**, then an RPM and a Flatpak (the AppImage exists; its first CI build still needs checking).
3. **Wide-gamut working space** so V-Gamut (and later Rec.2020 / ACES) colours stop clipping.
4. **Kelvin white balance and per-camera colour profiles**, lens correction (lensfun).
5. **Local adjustments**: gradients, radial, brush masks.
6. **GPU pipeline** (OpenGL/Vulkan compute or CUDA) so sliders stay live at full size.
7. **AI module** (see AI-MODELS.md): denoise, then upscale, then subject masks.
8. **LUT formats**: `.3dl`, HALD; tetrahedral interpolation.
9. **Batch export, ratings and flags.**
10. **ICC profile in 16-bit PNG/TIFF; EXIF copy without exiftool.**
11. **Better demosaic** (AMaZE needs a LibRaw build with the GPL pack).
12. **Testing more RAW formats** with real files, and a Windows build.
