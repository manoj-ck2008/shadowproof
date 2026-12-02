# SHADOWPROOF

**Don't trust the certificate. Check the shadow.**

[![CI](https://github.com/manoj-ck2008/shadowproof/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/manoj-ck2008/shadowproof/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/manoj-ck2008/shadowproof/badge)](https://scorecard.dev/viewer/?uri=github.com/manoj-ck2008/shadowproof)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB.svg)](pyproject.toml)
[![Offline Air-Gapped](https://img.shields.io/badge/Mode-Offline%20Zero--Key-10B981.svg)](docs/BENCHMARKS.md)
[![RFC 8785 + Ed25519](https://img.shields.io/badge/Integrity-RFC%208785%20%2B%20Ed25519-6366F1.svg)](docs/ARCHITECTURE.md)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/manoj-ck2008/shadowproof/blob/main/notebooks/shadowproof_colab.ipynb)

**SHADOWPROOF** is an open-source, offline-first forensic screening engine that verifies whether field photos, weighbridge slips, facility energy logs, GPS claims, and provenance metadata can physically coexist, with zero API keys required.

Designed for **OSINT verification**, **carbon MRV**, **Extended Producer Responsibility (EPR)**, and **field inspection evidence bundles**, SHADOWPROOF enforces a strict architectural firewall between probabilistic AI/OCR sensors (`Observer` protocol) and deterministic Python evaluators.

## Why SHADOWPROOF?

- **Physical Reality Over Paperwork:** Cross-checks `Astral` solar altitude/azimuth against camera clocks, weighbridge `gross - tare = net` conservation, facility electricity intensity (`kWh/t`), road transit speeds (`1.25x` tortuosity), 8-way dihedral perceptual image reuse (`D4` pHash + dHash + BKTree + ORB RANSAC), and `C2PA` Content Credentials.
- **Strict Epistemic Humility:** Missing evidence emits `info`, heuristic readings cap at `warn`, and accusatory vocabulary is blocked in CI via AST checks ([test_language.py](backend/tests/test_language.py)).
- **Air-Gapped & Privacy-Preserving:** All 12 core forensic checks run strictly offline with zero API keys. Optional AI/OCR sensors support air-gapped **Ollama**, OpenAI-compatible **vLLM**, local CPU **RapidOCR**, or Gemini.
- **Portable Cryptographic Proof:** Canonicalizes reports with **RFC 8785 (JCS)**, signs with **Ed25519**, and exports tamper-evident `.spbundle.zip` verification archives and vector PDFs.

## Five Forensic Pillars (12 Deterministic Checks)

```
Evidence Bundle (.jpg / .png / slips / case.json)
   ├── 1. Light & Weather    -> sun_scene, metadata, editing, weather_scene
   ├── 2. Numbers & Energy   -> slip_math, tonnage_match, capacity, energy_balance, continuity
   ├── 3. Image History      -> duplicate (8-way D4 pHash + dHash + BKTree + ORB RANSAC)
   ├── 4. Places & Times     -> geo (Ray-Casting geofence + tzfpy IANA TZ + road velocity)
   └── 5. Digital Provenance -> provenance (C2PA Content Credentials verification)
```

## 30-Second Quickstart (Zero API Keys)

Core offline forensic CLI, Python SDK, and FastAPI workstation:

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# Optional extras (C2PA, PDF signatures, local RapidOCR, MCP agent server, Gemini, dev tools):
# pip install -e ".[all,dev]"

# Launch workstation API & UI (serves built frontend + OpenAPI /docs)
shadowproof serve --host 127.0.0.1 --port 8000
```

Run the CLI against the committed calibration fixtures and inspect the self-verifying bundle:

```bash
shadowproof profiles list
shadowproof audit demo_data/caseA --profile ewaste_cpcb_in --bundle out/caseA.spbundle.zip --offline
shadowproof verify out/caseA.spbundle.zip
```

Observed CLI output on `demo_data/caseA`:

```text
Band: HIGH (Priority review) | Material inconsistencies: 4 | Warnings: 0 | Hash: f52c5f5a4f05b5cd...
Verification: VALID | Hash: f52c5f5a4f05b5cdfdd64921e2ce77a7a0a235c0c557757f069cafcc031a7d29
```

Python SDK usage:

```python
from pathlib import Path
from shadowproof.core.engine import audit_directory

report = audit_directory(Path("demo_data/caseA"), offline=True, profile_id="ewaste_cpcb_in")
print(report.band, report.material_inconsistencies, report.report_hash[:16])
```

MCP Agent Server (`stdio`):

```bash
shadowproof-mcp
```

## Calibration Benchmarks & Research Artifacts

Reproducible offline fixture suite (`python benchmarks/run_benchmarks.py --offline`, 13/13 assertions passing):

| Fixture | Expected Outcome | Offline Latency | Scenario |
| :--- | :--- | :--- | :--- |
| `caseA` | `HIGH` (4 fails: `duplicate`, `geo`, `slip_math`, `sun_scene`) | `599.81 ms` | Multi-pillar anomaly cluster |
| `caseB` | `LOW` (0 fails, 0 warns) | `305.48 ms` | Clean physical & documentary alignment |
| `caseC` | `REVIEW` (0 fails, 4 warns) | `474.91 ms` | Low-elevation twilight boundary zone |
| `caseD` | `REVIEW` (1 fail: `energy_balance`) | `128.21 ms` | C2PA credentialed capture + electricity balance floor |

- **Try in browser:** Open [notebooks/shadowproof_colab.ipynb](notebooks/shadowproof_colab.ipynb) for an interactive zero-setup walkthrough.
- **Methodology & Security:** Read [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/METHODOLOGY.md](docs/METHODOLOGY.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), and the JOSS-format paper in [paper/paper.md](paper/paper.md).

Frontend development & verification:

```bash
cd frontend
npm ci
npm test
npm run build
```

Docker deployment (with optional local Ollama VLM profile):

```bash
docker compose up --build
# Optional air-gapped local vision model:
docker compose --profile local-ai up --build
```

## Domain Profiles (`profiles/`)

| Profile ID | Scope | Jurisdiction |
| :--- | :--- | :--- |
| `ewaste_cpcb_in` | India E-Waste EPR (FY 2026-27 rules) | India (CPCB) |
| `plastic_epr_in` | Plastic Packaging EPR & extrusion energy bounds | India (CPCB) |
| `battery_epr` | Battery Waste / Black Mass Recovery | India / EU Battery Reg |
| `carbon_mrv` | Biochar / Forestry MRV & weather-cloud check | Global Voluntary Carbon |
| `generic_field_audit` | Universal OSINT / Berkeley Protocol audit | Global |

## Honest Limits & Contributing

- Automated findings are physical/documentary screening signals, never legal adjudication; every flagged item requires human auditor review.
- Contributions welcome across new regional YAML domain profiles, OCR/VLM observers, and benchmark calibration cases. See [CONTRIBUTING.md](CONTRIBUTING.md), [Methodology](docs/METHODOLOGY.md), [Benchmarks](docs/BENCHMARKS.md), and [Threat Model](docs/THREAT_MODEL.md).

## License

`MIT` ([LICENSE](LICENSE)), verified via [scripts/check_licenses.py](scripts/check_licenses.py).
