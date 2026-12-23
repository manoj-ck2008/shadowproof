# SHADOWPROOF

> **Don't trust the certificate. Check the shadow.**

[![CI](https://github.com/manoj-ck2008/shadowproof/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/manoj-ck2008/shadowproof/actions/workflows/ci.yml)
[![OpenSSF Scorecard](https://api.scorecard.dev/projects/github.com/manoj-ck2008/shadowproof/badge)](https://scorecard.dev/viewer/?uri=github.com/manoj-ck2008/shadowproof)
[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Open In Colab](https://colab.research.google.com/assets/colab-badge.svg)](https://colab.research.google.com/github/manoj-ck2008/shadowproof/blob/main/notebooks/shadowproof_colab.ipynb)

Offline-first forensic screening engine that checks whether field photos, weighbridge slips, facility energy logs, GPS coordinates, and provenance metadata can physically coexist. An audit tool should not need an API key to notice the sun was in the wrong sky.

Built for OSINT screening, carbon MRV, Extended Producer Responsibility (EPR), and field inspection bundles, SHADOWPROOF keeps probabilistic AI/OCR sensors (`Observer` protocol) strictly isolated from deterministic Python evaluators.

## Why It Exists

- **Physics over paperwork:** Cross-checks `Astral` solar altitude and azimuth against camera timestamps, weighbridge `gross - tare = net` arithmetic, facility electricity intensity (`kWh/t`), road transit speeds (`1.25x` tortuosity), 8-way dihedral perceptual image reuse (pHash + dHash + BKTree + ORB RANSAC), and `C2PA` Content Credentials.
- **Epistemic discipline:** Missing data emits `info`, heuristic checks cap at `warn`, and accusatory wording is blocked in CI via AST checks ([backend/tests/test_language.py](backend/tests/test_language.py)).
- **Air-gapped by default:** Every core forensic check runs locally with zero API keys. Optional AI/OCR extraction plugs into air-gapped Ollama, OpenAI-compatible vLLM, local CPU RapidOCR, or Gemini.
- **Portable signed proof:** Canonicalizes reports with RFC 8785 (JCS), signs with Ed25519, and exports self-verifying `.spbundle.zip` archives and vector PDFs.

## Five Pillars (12 Deterministic Checks)

```text
Evidence Bundle (.jpg / .png / slips / case.json)
   |-- 1. Light & Weather    -> sun_scene, metadata, editing, weather_scene
   |-- 2. Numbers & Energy   -> slip_math, tonnage_match, capacity, energy_balance, continuity
   |-- 3. Image History      -> duplicate (8-way D4 pHash + dHash + BKTree + ORB RANSAC)
   |-- 4. Places & Times     -> geo (Ray-Casting geofence + tzfpy IANA TZ + road velocity)
   +-- 5. Digital Provenance -> provenance (C2PA Content Credentials verification)
```

## Quickstart (Zero API Keys)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
pip install -e .

# Optional extras (C2PA, PDF signatures, local RapidOCR, MCP server, Gemini, dev tools):
# pip install -e ".[all,dev]"

# Launch workstation API and UI (serves built frontend + OpenAPI /docs)
shadowproof serve --host 127.0.0.1 --port 8000
```

Run the CLI against the bundled calibration fixtures and verify the signed archive:

```bash
shadowproof profiles list
shadowproof audit demo_data/caseA --profile ewaste_cpcb_in --bundle out/caseA.spbundle.zip --offline
shadowproof verify out/caseA.spbundle.zip
```

Expected output on `demo_data/caseA`:

```text
Band: HIGH (Priority review) | Material inconsistencies: 4 | Warnings: 0 | Hash: f52c5f5a4f05b5cd...
Verification: VALID | Hash: f52c5f5a4f05b5cdfdd64921e2ce77a7a0a235c0c557757f069cafcc031a7d29
```

Python SDK:

```python
from pathlib import Path
from shadowproof.core.engine import audit_directory

report = audit_directory(Path("demo_data/caseA"), offline=True, profile_id="ewaste_cpcb_in")
print(report.band, report.material_inconsistencies, report.report_hash[:16])
```

MCP server (`stdio`):

```bash
shadowproof-mcp
```

## Calibration Fixtures & Docs

Run the reproducible offline fixture suite (`python benchmarks/run_benchmarks.py --offline`):

| Fixture | Expected Outcome | Scenario |
| :--- | :--- | :--- |
| `caseA` | `HIGH` (`duplicate`, `geo`, `slip_math`, `sun_scene`) | Multi-pillar inconsistency cluster |
| `caseB` | `LOW` (0 fails, 0 warns) | Clean physical and documentary alignment |
| `caseC` | `REVIEW` (0 fails, 4 warns) | Low-elevation twilight boundary |
| `caseD` | `REVIEW` (`energy_balance`) | C2PA credentialed capture + electricity balance floor |

- **Browser walkthrough:** [notebooks/shadowproof_colab.ipynb](notebooks/shadowproof_colab.ipynb)
- **Architecture & methodology:** [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md), [docs/METHODOLOGY.md](docs/METHODOLOGY.md), [docs/THREAT_MODEL.md](docs/THREAT_MODEL.md), [docs/BENCHMARKS.md](docs/BENCHMARKS.md), and [paper/paper.md](paper/paper.md)

Frontend tests and build:

```bash
cd frontend
npm ci
npm test
npm run build
```

Docker (with optional local Ollama vision profile):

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
| `carbon_mrv` | Biochar / Reforestation / Cookstove MRV | Global |
| `generic_field_audit` | General OSINT & Media Screening | Global |

## License

MIT. See [LICENSE](LICENSE).
