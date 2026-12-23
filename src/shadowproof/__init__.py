"""SHADOWPROOF: Deterministic forensic screening engine for environmental and OSINT evidence."""

from importlib.metadata import PackageNotFoundError, version as _pkg_version

from PIL import Image

from shadowproof.core.engine import ForensicEngine, audit_directory, verify_bundle
from shadowproof.core.models import Case, CaseReport, CheckResult, Evidence, ExifInfo, SlipFields

# Global decompression-bomb guardrail active across API, CLI, SDK, and MCP entrypoints
MAX_IMAGE_PIXELS = 50_000_000
Image.MAX_IMAGE_PIXELS = MAX_IMAGE_PIXELS

try:
    __version__ = _pkg_version("shadowproof")
except PackageNotFoundError:
    __version__ = "2.0.0"

__all__ = [
    "Case",
    "CaseReport",
    "CheckResult",
    "Evidence",
    "ExifInfo",
    "ForensicEngine",
    "MAX_IMAGE_PIXELS",
    "SlipFields",
    "__version__",
    "audit_directory",
    "verify_bundle",
]
