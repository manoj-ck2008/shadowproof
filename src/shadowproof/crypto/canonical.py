"""RFC 8785 (JCS) canonical JSON serialization and dual-version hashing."""

import copy
import hashlib
import json
import math
from typing import Any
import rfc8785


def _assert_finite(obj: Any) -> None:
    if isinstance(obj, float):
        if not math.isfinite(obj):
            raise ValueError(f"Non-finite float {obj!r} is forbidden in canonical report JSON")
    elif isinstance(obj, dict):
        for k, v in obj.items():
            if not isinstance(k, str):
                raise ValueError(f"Non-string dict key {k!r} is forbidden in RFC 8785 JCS")
            _assert_finite(v)
    elif isinstance(obj, list):
        for item in obj:
            _assert_finite(item)


def compute_canonical_bytes(report_dict: dict[str, Any]) -> bytes:
    """Serialize CaseReport to canonical bytes (RFC 8785 JCS for v2, sorted JSON for legacy v1.1)."""
    clean_dict = copy.deepcopy(report_dict)
    clean_dict.pop("report_hash", None)
    clean_dict.pop("signature", None)
    _assert_finite(clean_dict)

    if clean_dict.get("canon_version") == "jcs-rfc8785-v1":
        return rfc8785.dumps(clean_dict)

    return json.dumps(
        clean_dict,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
    ).encode("utf-8")


def compute_canonical_hash(report_dict: dict[str, Any]) -> str:
    """Compute SHA-256 hex digest of canonical CaseReport JSON."""
    return hashlib.sha256(compute_canonical_bytes(report_dict)).hexdigest()
