"""Observer protocol and shared image preprocessing utilities."""

import io
from pathlib import Path
from typing import Protocol, runtime_checkable
from PIL import Image, ImageOps

from shadowproof.core.models import Evidence
from shadowproof.observers.schemas import SceneRead, SlipRead


@runtime_checkable
class Observer(Protocol):
    """Protocol for AI / OCR / CV observers."""

    async def read_scene(self, evidence: Evidence, path: Path) -> SceneRead:
        ...

    async def read_slip(self, evidence: Evidence, path: Path) -> SlipRead:
        ...


def preprocess_image_bytes(path: Path, max_side: int = 1280, quality: int = 85) -> bytes:
    """Preprocess image: transpose EXIF, downscale to max_side, save as JPEG without EXIF tags."""
    with Image.open(path) as img:
        img_trans = ImageOps.exif_transpose(img).convert("RGB")
        w, h = img_trans.size
        if max(w, h) > max_side:
            scale = max_side / float(max(w, h))
            new_size = (max(1, int(w * scale)), max(1, int(h * scale)))
            img_trans = img_trans.resize(new_size, Image.Resampling.LANCZOS)
        buf = io.BytesIO()
        img_trans.save(buf, format="JPEG", quality=quality)
        return buf.getvalue()
