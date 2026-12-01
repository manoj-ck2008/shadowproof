# SHADOWPROOF

![Python 3.11+](https://img.shields.io/badge/Python-3.11%2B-3776AB?logo=python)
![FastAPI](https://img.shields.io/badge/FastAPI-0.115%2B-009688?logo=fastapi)
![React 18](https://img.shields.io/badge/React-18-61DAFB?logo=react)
![Tests](https://img.shields.io/badge/Pytest-36%20Tests%20Passing-success)
![License](https://img.shields.io/badge/License-MIT-blue)

Forensic pre-audit engine for e-waste EPR (Extended Producer Responsibility) claims.

**Tagline:** Don't trust the certificate. Check the shadow.

---

## Overview

SHADOWPROOF cross-checks evidence attached to an e-waste EPR claim (site photos, weighbridge slips, claimed tonnages, plant capacity) against physical constraints, document arithmetic, spatial-temporal feasibility, and perceptual image reuse. Instead of issuing opaque scores, it streams step-by-step derivations explaining every material inconsistency and outputs a SHA-256 verifiable PDF report.

### Design Principles
- **Observation vs. Verdict Separation:** AI models (`google-genai`, cached on disk by `sha256 + task + PROMPT_VERSION`) only emit structured scene or slip readings. Pure deterministic Python rules compute check statuses.
- **Honest Offline Fallback:** When AI is offline or uncached, an OpenCV heuristic reading runs and caps `sun_scene` at `warn` (never `fail` without a verified AI or human reading).
- **Tamper-Evident Reports:** Reports compute a canonical SHA-256 hash (`report_hash`) verified locally or via `/verify/{report_hash}` (`MATCH` vs. `MISMATCH` on any 1-byte modification) plus an offline QR code.

---

## Architecture Pipeline

```mermaid
flowchart LR
    Upload["Evidence Upload (Photos + Slips)"] --> Store["CaseStore (SHA-256 + EXIF + pHash)"]
    Store --> Pipeline["Concurrent Check Pipeline (CANON_ORDER + SSE)"]
    Pipeline --> Light["1. Light & Time: sun_scene (astral), metadata, editing"]
    Pipeline --> Numbers["2. Numbers: slip_math, tonnage_match, capacity"]
    Pipeline --> Images["3. Images: duplicate (pHash intra-case & pool)"]
    Pipeline --> Geo["4. Places & Times: geo (plant radius & route velocity)"]
    Light --> Bands["Risk Banding (LOW / REVIEW / HIGH)"]
    Numbers --> Bands
    Images --> Bands
    Geo --> Bands
    Bands --> Export["ReportLab PDF + Offline QR + /verify/{hash}"]
```

---

## The Four Forensic Questions

1. **Can the light and the time coexist?** `sun_scene` (cross-checking `astral` solar elevation/azimuth at claimed coordinates and fixed IST `+05:30` against observed scene lighting), supported by `metadata` and `editing`.
2. **Can the numbers coexist?** `slip_math` (gross/tare/net arithmetic), `tonnage_match`, and `capacity`.
3. **Can the images coexist?** `duplicate` (perceptual hashing intra-case and against historical seed pool).
4. **Can the places and times coexist?** `geo` (plant geofence radius and route velocity feasibility).

---

## Honest Limit

Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, not skilled manipulation. The stronger standard is cryptographically signed capture at source.

---

## Quick Start

### 1. Backend Setup (Isolated Virtual Environment)
```bash
python -m venv .venv
# Windows PowerShell:
.\.venv\Scripts\Activate.ps1
# macOS / Linux:
# source .venv/bin/activate

pip install -r requirements.txt
```

Copy `.env.example` to `.env` if you want live Gemini readings (`GEMINI_API_KEY=...`). Demo cases (`caseA`, `caseB`) include committed offline AI cache readings and run 100% offline with zero API keys.

### 2. Build Frontend & Launch Server
```bash
cd frontend
npm install
npm run build
cd ..

python scripts/dev.py run
```
Open `http://localhost:8000` in your browser.

---

## Key API Endpoints

| Method & Route | Purpose |
| :--- | :--- |
| `GET /api/health` | System health, AI readiness, and demo cache completeness |
| `GET /api/demo/cases` | List demo audit cases (`caseA`, `caseB`) |
| `POST /api/demo/load/{key}` | Instantiate a demo case into local storage |
| `POST /api/cases` & `POST /api/cases/{id}/evidence` | Create custom claim case and upload JPEG/PNG evidence |
| `GET /api/cases/{id}/analyze/stream` | Execute concurrent forensic pipeline and stream SSE events |
| `GET /api/cases/{id}/report` & `/report.pdf` | Fetch JSON report or download ReportLab PDF with QR |
| `GET /verify/{report_hash}` | Public HTML or JSON (`?json=1`) SHA-256 integrity verification |

---

## Testing & Verification

All tasks run through `scripts/dev.py`:
- `python scripts/dev.py test`: Execute the pytest suite
- `python scripts/dev.py verify-offline`: Execute hermetic offline verification (`OFFLINE_MODE=true` with external sockets blocked)
- `python scripts/dev.py demo-data`: Rebuild demo fixtures and assert invariants
- `python scripts/dev.py ai-smoke`: Verify live Gemini SDK reading

---

## License

MIT. See [LICENSE](LICENSE).
