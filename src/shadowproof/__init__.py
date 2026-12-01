"""SHADOWPROOF: Deterministic forensic screening engine for environmental and OSINT evidence."""

from shadowproof.core.engine import ForensicEngine, audit_directory, verify_bundle
from shadowproof.core.models import Case, CaseReport, CheckResult, Evidence, ExifInfo, SlipFields

__version__ = "2.0.0-dev"

__all__ = [
    "Case",
    "CaseReport",
    "CheckResult",
    "Evidence",
    "ExifInfo",
    "ForensicEngine",
    "SlipFields",
    "__version__",
    "audit_directory",
    "verify_bundle",
]
