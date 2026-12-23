"""Reproducible offline calibration benchmark suite for SHADOWPROOF v2.0."""

import asyncio
import json
import os
import sys
import tempfile
import time
from pathlib import Path
from typing import Any

import yaml

from shadowproof.core.paths import get_root_dir
from shadowproof.core.pipeline import analyze_case
from shadowproof.observers.gemini import GeminiObserver
from shadowproof.storage.sqlite_repo import SQLiteCaseRepository


def _evaluate_benchmarks(offline: bool = True) -> dict[str, Any]:
    root = get_root_dir()
    manifest_path = root / "benchmarks" / "manifest.yaml"
    manifest = yaml.safe_load(manifest_path.read_text(encoding="utf-8"))

    if offline:
        os.environ["OFFLINE_MODE"] = "true"

    observer = GeminiObserver(offline_mode=offline)
    results_summary: list[dict[str, Any]] = []
    passed_assertions = 0
    total_assertions = 0

    with tempfile.TemporaryDirectory() as tmp:
        tmp_dir = Path(tmp)
        store = SQLiteCaseRepository(
            data_dir=tmp_dir,
            demo_dir=root / "demo_data",
        )

        for entry in manifest.get("cases", []):
            key = entry["key"]
            case_dir = root / "demo_data" / key
            if not case_dir.exists():
                results_summary.append({"key": key, "status": "missing"})
                continue

            t0 = time.perf_counter()
            case_id = store.create_case_from_demo(key)
            report = asyncio.run(analyze_case(case_id, store, observer))
            wall_ms = round((time.perf_counter() - t0) * 1000.0, 2)

            failing_ids = [r.id for r in report.results if r.status == "fail"]
            checks_present = {r.id for r in report.results}

            ok = True
            checks_log: list[str] = []

            if "expected_band" in entry:
                total_assertions += 1
                if report.band == entry["expected_band"]:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"band={report.band} != {entry['expected_band']}")

            if "expected_band_in" in entry:
                total_assertions += 1
                if report.band in entry["expected_band_in"]:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"band={report.band} not in {entry['expected_band_in']}")

            if "expected_min_fails" in entry:
                total_assertions += 1
                if report.material_inconsistencies >= entry["expected_min_fails"]:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"fails={report.material_inconsistencies} < {entry['expected_min_fails']}")

            if "expected_max_fails" in entry:
                total_assertions += 1
                if report.material_inconsistencies <= entry["expected_max_fails"]:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"fails={report.material_inconsistencies} > {entry['expected_max_fails']}")

            if "expected_max_warns" in entry:
                total_assertions += 1
                if report.warnings <= entry["expected_max_warns"]:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"warns={report.warnings} > {entry['expected_max_warns']}")

            for cid in entry.get("expected_fail_checks", []):
                total_assertions += 1
                if cid in failing_ids:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"expected fail check {cid} missing")

            for cid in entry.get("expected_checks_present", []):
                total_assertions += 1
                if cid in checks_present:
                    passed_assertions += 1
                else:
                    ok = False
                    checks_log.append(f"expected check {cid} missing")

            results_summary.append(
                {
                    "key": key,
                    "label": entry.get("label", key),
                    "expected_outcome": entry.get("expected_fail_checks") or entry.get("expected_band") or entry.get("expected_band_in") or entry.get("expected_checks_present") or [],
                    "band": report.band,
                    "fails": report.material_inconsistencies,
                    "warns": report.warnings,
                    "wall_ms": wall_ms,
                    "failing_ids": sorted(set(failing_ids)),
                    "ok": ok,
                    "notes": checks_log,
                }
            )

    return {
        "schema": "shadowproof.benchmarks.v2",
        "offline": offline,
        "assertions_passed": passed_assertions,
        "assertions_total": total_assertions,
        "all_passed": passed_assertions == total_assertions and total_assertions > 0,
        "cases": results_summary,
    }


def write_outputs(summary: dict[str, Any]) -> None:
    root = get_root_dir()
    with open(root / "benchmarks" / "results.json", "w", encoding="utf-8", newline="\n") as f:
        f.write(json.dumps(summary, indent=2) + "\n")

    lines = [
        "# SHADOWPROOF v2.0 Calibration Benchmarks",
        "",
        f"- **Execution Mode:** `{'offline (hermetic)' if summary['offline'] else 'live'}`",
        f"- **Assertions Passed:** `{summary['assertions_passed']} / {summary['assertions_total']}`",
        "",
        "| Benchmark Case | Expected Outcome | Observed Fails | Observed Band | Fails | Warns | Wall Time (ms) | Status |",
        "| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |",
    ]
    for c in summary["cases"]:
        status_str = "PASS" if c.get("ok") else f"FAIL ({'; '.join(c.get('notes', []))})"
        lines.append(
            f"| `{c['key']}` ({c.get('label', '')}) | `{c.get('expected_outcome', [])}` | "
            f"`{c.get('failing_ids', [])}` | `{c.get('band', 'N/A')}` | {c.get('fails', '-')} | "
            f"{c.get('warns', '-')} | {c.get('wall_ms', '-')} | {status_str} |"
        )
    lines.append("")
    with open(root / "docs" / "BENCHMARKS.md", "w", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


if __name__ == "__main__":
    args = set(sys.argv[1:])
    offline_flag = "--live" not in args
    check_only = "--check" in args
    summary = _evaluate_benchmarks(offline=offline_flag)
    if not check_only:
        write_outputs(summary)
    print(json.dumps(summary, indent=2))
    sys.exit(0 if summary["all_passed"] else 1)
