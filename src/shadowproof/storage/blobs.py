"""Content-addressed blob and thumbnail store."""

import hashlib
import io
from pathlib import Path
import uuid
from PIL import Image, ImageOps

Image.MAX_IMAGE_PIXELS = 50_000_000


class ContentAddressedBlobStore:
    """Stores immutable evidence blobs and thumbnails keyed by SHA-256."""

    def __init__(self, data_dir: Path):
        self.blobs_dir = data_dir / "blobs"
        self.thumbs_dir = data_dir / "thumbs"
        self.blobs_dir.mkdir(parents=True, exist_ok=True)
        self.thumbs_dir.mkdir(parents=True, exist_ok=True)

    @staticmethod
    def compute_sha256_bytes(data: bytes) -> str:
        return hashlib.sha256(data).hexdigest()

    def _atomic_write_bytes(self, target: Path, data: bytes) -> None:
        target.parent.mkdir(parents=True, exist_ok=True)
        if target.exists():
            return
        tmp = target.with_name(f"{target.name}.{uuid.uuid4().hex}.tmp")
        with open(tmp, "wb") as f:
            f.write(data)
        tmp.replace(target)

    def put_blob(self, content: bytes, ext: str) -> tuple[str, Path]:
        """Store raw file bytes atomically under blobs/{sha[:2]}/{sha}{ext}."""
        sha = self.compute_sha256_bytes(content)
        norm_ext = ext if ext.startswith(".") else f".{ext}"
        dest = self.blobs_dir / sha[:2] / f"{sha}{norm_ext.lower()}"
        self._atomic_write_bytes(dest, content)
        return sha, dest

    def put_thumbnail(self, sha256: str, content: bytes) -> Path | None:
        """Generate and store 640px JPEG thumbnail under thumbs/{sha[:2]}/{sha}.jpg."""
        dest = self.thumbs_dir / sha256[:2] / f"{sha256}.jpg"
        if dest.exists():
            return dest
        try:
            with Image.open(io.BytesIO(content)) as img:
                img_rgb = ImageOps.exif_transpose(img).convert("RGB")
                img_rgb.thumbnail((640, 640), Image.Resampling.LANCZOS)
                buf = io.BytesIO()
                img_rgb.save(buf, format="JPEG", quality=85)
                self._atomic_write_bytes(dest, buf.getvalue())
                return dest
        except Exception:
            return None

    def get_blob_path(self, sha256: str, ext: str | None = None) -> Path | None:
        bucket = self.blobs_dir / sha256[:2]
        if not bucket.exists():
            return None
        if ext:
            norm_ext = ext if ext.startswith(".") else f".{ext}"
            cand = bucket / f"{sha256}{norm_ext.lower()}"
            return cand if cand.exists() else None
        for p in bucket.glob(f"{sha256}.*"):
            return p
        return None

    def get_thumbnail_path(self, sha256: str) -> Path | None:
        p = self.thumbs_dir / sha256[:2] / f"{sha256}.jpg"
        return p if p.exists() else None
