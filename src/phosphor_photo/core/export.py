# SPDX-License-Identifier: GPL-3.0-or-later
# Copyright (C) 2026 Dennis Godowsky
"""Writing finished pictures out. Never touches the original."""

from __future__ import annotations

import os
import shutil
import subprocess
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np
from PIL import Image, ImageCms

from .edits import EditState
from .loader import make_preview
from .pipeline import geometry_size, render, to_uint8, to_uint16

FORMATS = {
    "JPEG": (".jpg", 8),
    "PNG (16-bit)": (".png", 16),
    "TIFF (16-bit)": (".tif", 16),
}


@dataclass
class ExportOptions:
    fmt: str = "JPEG"
    quality: int = 95
    long_edge: int = 0  # 0 = full size
    subsampling_444: bool = True
    metadata: str = "no_gps"  # a key of METADATA


def _srgb_icc() -> bytes:
    return ImageCms.ImageCmsProfile(ImageCms.createProfile("sRGB")).tobytes()


METADATA = {
    "no_gps": "Keep, without location",
    "all": "Keep everything",
    "none": "Remove everything",
}


def copy_metadata(src: str, dest: str, mode: str = "no_gps") -> bool:
    """Copy EXIF/XMP from the source into the export with exiftool, if it's installed.

    Orientation is reset, because the pixels are already turned. Embedded thumbnails and
    previews are never copied: they'd still show whatever was cropped away. "no_gps" also drops place
    names and the camera maker's private notes. Returns True if
    tags were copied."""
    tool = shutil.which("exiftool")
    if mode == "none" or not tool:
        return False
    skip = ["--ThumbnailImage", "--PreviewImage", "--JpgFromRaw", "--OtherImage", "--IFD1:all", "--PhotoshopThumbnail"]
    # Panasonic keeps the lens name only in its private notes; a later -all:all wins if there's a proper one
    first = ["-ExifIFD:LensModel<LensID"]
    if mode != "all":
        skip += ["--GPS:all", "--GPS*", "--XMP-exif:GPS*", "--Geotag", "--Geolocation*"]
        # cameras can also write place names, in their private notes (with an internal serial number)
        skip += ["--MakerNotes"]
        skip += [f"--{t}*" for t in ("City", "Country", "State", "Province", "Location", "Sub-location", "Landmark")]
    try:
        subprocess.run(
            [tool, "-q", "-overwrite_original", "-TagsFromFile", src, *first, "-all:all", *skip, "-Orientation#=1", dest],
            check=True,
            capture_output=True,
            timeout=60,
        )
        return True
    except (subprocess.SubprocessError, OSError):
        return False


def free_name(folder: str | os.PathLike, stem: str, suffix: str, taken: set[str] = frozenset()) -> Path:
    """A file name in `folder` that isn't used yet: stem.jpg, stem-2.jpg, stem-3.jpg..."""
    n = 1
    while True:
        p = Path(folder) / f"{stem}{'' if n == 1 else f'-{n}'}{suffix}"
        if not p.exists() and str(p) not in taken:
            return p
        n += 1


def export_image(
    linear_full: np.ndarray,
    state: EditState,
    dest: str | os.PathLike,
    opts: ExportOptions,
    source_path: str | None = None,
) -> Path:
    """Render at full size (or resized) and write. The edit is applied after resizing, so
    sharpening and noise reduction are tuned to the size that's actually delivered."""
    dest = Path(dest)
    suffix, bits = FORMATS[opts.fmt]
    keep = opts.fmt == "JPEG" and dest.suffix.lower() in (".jpg", ".jpeg")
    if not keep and dest.suffix.lower() != suffix:
        dest = dest.with_suffix(suffix)
    img, scale = linear_full, 1.0
    if opts.long_edge:
        # long_edge is the size of the *finished* picture; desqueeze, straighten and crop change it
        h, w = linear_full.shape[:2]
        out_long = max(geometry_size(w, h, state))
        r = opts.long_edge / out_long
        if r < 1.0:
            img, scale = make_preview(linear_full, max(int(round(max(h, w) * r)), 1))
    d = render(img, state, scale=scale)

    tmp = dest.with_name(dest.name + ".partial")
    try:
        if opts.fmt == "JPEG":
            Image.fromarray(to_uint8(d), "RGB").save(
                tmp,
                format="JPEG",
                quality=int(opts.quality),
                subsampling=0 if opts.subsampling_444 else 2,
                optimize=True,
                icc_profile=_srgb_icc(),
            )
        else:
            ok_array = to_uint16(d)[..., ::-1]  # RGB -> BGR for OpenCV
            ext = ".png" if opts.fmt.startswith("PNG") else ".tif"
            ok, buf = cv2.imencode(ext, np.ascontiguousarray(ok_array))
            if not ok:
                raise OSError("encoding failed")
            tmp.write_bytes(buf.tobytes())
        os.replace(tmp, dest)
    finally:
        if tmp.exists():
            tmp.unlink()
    if source_path:
        copy_metadata(source_path, str(dest), opts.metadata)
    return dest
