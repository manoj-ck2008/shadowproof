# SHADOWPROOF v2.0 Calibration Benchmarks

- **Execution Mode:** `offline (hermetic)`
- **Assertions Passed:** `13 / 13`

| Benchmark Case | Expected Outcome | Observed Band | Fails | Warns | Wall Time (ms) | Status |
| :--- | :--- | :--- | ---: | ---: | ---: | :--- |
| `caseA` (Case A (Multi-pillar anomaly cluster)) | `['duplicate', 'geo', 'slip_math', 'sun_scene']` | `HIGH` | 4 | 0 | 585.39 | PASS |
| `caseB` (Case B (Clean physical & documentary alignment)) | `[]` | `LOW` | 0 | 0 | 294.53 | PASS |
| `caseC` (Case C (Low-elevation twilight boundary zone)) | `[]` | `REVIEW` | 0 | 4 | 464.67 | PASS |
| `caseD` (Case D (C2PA credentialed capture + electricity balance floor)) | `['energy_balance']` | `REVIEW` | 1 | 0 | 128.74 | PASS |
