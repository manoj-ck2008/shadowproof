# SHADOWPROOF v2.0 Calibration Benchmarks

- **Execution Mode:** `offline (hermetic)`
- **Assertions Passed:** `13 / 13`

| Benchmark Case | Expected Outcome | Observed Fails | Observed Band | Fails | Warns | Wall Time (ms) | Status |
| :--- | :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `caseA` (Case A (Multi-pillar anomaly cluster)) | `['sun_scene', 'duplicate', 'slip_math', 'geo']` | `['duplicate', 'geo', 'slip_math', 'sun_scene']` | `HIGH` | 4 | 0 | 700.04 | PASS |
| `caseB` (Case B (Clean physical & documentary alignment)) | `LOW` | `[]` | `LOW` | 0 | 0 | 372.93 | PASS |
| `caseC` (Case C (Low-elevation twilight boundary zone)) | `['LOW', 'REVIEW']` | `[]` | `REVIEW` | 0 | 4 | 546.41 | PASS |
| `caseD` (Case D (C2PA credentialed capture + electricity balance floor)) | `['provenance', 'energy_balance']` | `['energy_balance']` | `REVIEW` | 1 | 0 | 136.46 | PASS |
