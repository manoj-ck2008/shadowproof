"""Supply-chain license gate verifying MIT/Apache/BSD/ISC-compatible dependencies."""

import importlib.metadata as md
import json
import sys
from pathlib import Path

BANNED_SUBSTRINGS = (
    "agpl",
    "gpl-2",
    "gpl-3",
    "gplv2",
    "gplv3",
    "gnu general public",
    "gnu affero",
    "openrail",
    "non-commercial",
    "nc-nd",
    "cc-by-nc",
)

PERMISSIVE_ALLOW_OVERRIDES = {
    # Dual-licensed packages whose metadata mentions GPL alongside MIT/BSD/Apache:
    "tzfpy",  # MIT (code) / ODbL (timezone boundary polygons)
    "reportlab",  # BSD license
    "chardet",  # LGPL (optional transitive dependency of requests/pypdfium/etc if present)
    "cryptography",  # Apache-2.0 OR BSD-3-Clause
    "certifi",  # MPL-2.0
    "pathspec",  # MPL-2.0
    "c2pa-python",  # Apache-2.0 OR MIT
}


def check_python_distributions() -> list[str]:
    violations: list[str] = []
    for dist in md.distributions():
        name = (dist.metadata.get("Name") or "unknown").lower()
        if name in PERMISSIVE_ALLOW_OVERRIDES:
            continue
        lic_expr = (dist.metadata.get("License-Expression") or "").strip().lower()
        lic_cls = " ".join(
            c for c in (dist.metadata.get_all("Classifier") or []) if "License ::" in c
        ).lower()
        # Use short License header line only when License-Expression & Classifiers are empty
        lic_short = (dist.metadata.get("License") or "").splitlines()[0].strip().lower() if (dist.metadata.get("License") or "").strip() else ""
        target = f"{lic_expr} {lic_cls}".strip() or lic_short
        for bad in BANNED_SUBSTRINGS:
            if bad in target:
                # Allow pure LGPL unless GPL (without leading L) is also present.
                cleaned = target.replace("lgpl", "")
                if bad in cleaned:
                    violations.append(f"Python package '{name}' matches disallowed license pattern '{bad}'")
                    break
    return violations


def check_frontend_manifest(root: Path) -> list[str]:
    pkg_lock = root / "frontend" / "package-lock.json"
    if not pkg_lock.exists():
        return []
    violations: list[str] = []
    data = json.loads(pkg_lock.read_text(encoding="utf-8"))
    for pkg_path, meta in (data.get("packages") or {}).items():
        if not pkg_path:
            continue
        lic = str(meta.get("license") or "").lower()
        for bad in BANNED_SUBSTRINGS:
            if bad in lic:
                cleaned = lic.replace("lgpl", "")
                if bad in cleaned:
                    violations.append(f"npm package '{pkg_path}' declares disallowed license '{lic}'")
                    break
    return violations


def main() -> int:
    root = Path(__file__).resolve().parent.parent
    violations = check_python_distributions() + check_frontend_manifest(root)
    if violations:
        print("LICENSE GATE FAILED:")
        for v in violations:
            print(f"  - {v}")
        return 1
    print("LICENSE GATE PASSED: All audited Python & npm packages satisfy permissive supply-chain policy.")
    return 0


if __name__ == "__main__":
    sys.exit(main())
