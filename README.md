# SHADOWPROOF v2.0

> **"Don't trust the certificate. Check the shadow."**

**SHADOWPROOF** is an MIT-licensed, offline-first physical and documentary consistency screening engine for Extended Producer Responsibility (EPR), carbon MRV, and field inspection evidence bundles.

Every check compares two independent constraints to test whether submitted records can physically coexist, while strictly separating probabilistic AI/OCR observation from pure deterministic evaluation.

## Five Forensic Pillars (12 Deterministic Checks)

1. **Light & Weather (`sun_scene`, `metadata`, `editing`, `weather_scene`)**
   Compares Astral v3 solar elevation, solar azimuth, and meteorological cues against EXIF timestamps and GPS-derived local IANA timezones (`tzfpy`). Includes an interactive 3-point **Shadow Caliper**.
2. **Numbers & Energy (`slip_math`, `tonnage_match`, `capacity`, `energy_balance`, `continuity`)**
   Enforces weighbridge conservation of mass (`gross - tare = net`), bundle reconciliation, permitted capacity utilization, facility electricity consumption floors (`kWh/t`), and slip serial/timestamp continuity.
3. **Image History (`duplicate`)**
   Detects photo reuse across all 8 Dihedral D4 flip/rotation symmetries using perceptual `pHash` + `dHash`, multi-index SQLite lookup, `BKTree`, and OpenCV ORB RANSAC homography confirmation.
4. **Places & Times (`geo`)**
   Verifies Ray-Casting facility geofence containment, Haversine distance, offline city labeling, and device-aware road travel velocity (`1.25x` tortuosity).
5. **Digital Provenance (`provenance`)**
   Reads cryptographic **C2PA Content Credentials** manifests (`c2pa-python`) without penalizing cameras lacking C2PA support (`info`).

## Quickstart (Zero API Key / Offline Ready)

```bash
python -m venv .venv
source .venv/bin/activate  # Windows: .\.venv\Scripts\activate
pip install -r requirements.txt
pip install -e ".[all,dev]"

# Launch workstation API & UI
uvicorn shadowproof.api.main:app --host 127.0.0.1 --port 8000
```

Frontend development:

```bash
cd frontend
npm ci
npm run build
```

Docker deployment (with optional local Ollama VLM profile):

```bash
docker compose up --build
# Optional air-gapped local vision model:
docker compose --profile local-ai up --build
```

## CLI & MCP Agent Interface

```bash
shadowproof profiles list
shadowproof audit demo_data/caseA --profile ewaste_cpcb_in --bundle out/caseA.spbundle.zip
shadowproof verify out/caseA.spbundle.zip
shadowproof keygen --out-dir ./keys
shadowproof-mcp
```

## Domain Profiles (`profiles/`)

- `ewaste_cpcb_in`: India E-Waste EPR (CPCB)
- `plastic_epr_in`: India Plastic EPR
- `battery_epr`: Battery EPR Audit
- `carbon_mrv`: Carbon MRV Field Audit
- `generic_field_audit`: Universal OSINT Field Audit

## Reproducible Integrity & Verification

Every report computes an **RFC 8785 (JCS)** canonical SHA-256 digest, signs with the operator's **Ed25519** key (`/.well-known/shadowproof-pubkey.pem`), and exports a self-verifying `.spbundle.zip` archive and pure-ReportLab vector PDF v2.

## Honest Limits & Epistemic Guardrails

- Automated checks report physical and documentary screening observations only; human auditor corroboration is mandatory.
- Missing inputs emit `info` (never silently coerced to `pass`). Uncalibrated heuristic signals cap at `warn`.
- Accusatory legal verdicts are banned across user-facing outputs and enforced via AST scanning (`backend/tests/test_language.py`).
- See [Methodology](docs/METHODOLOGY.md), [Calibration Benchmarks](docs/BENCHMARKS.md), and [Threat Model](docs/THREAT_MODEL.md).

## License

`MIT` ([LICENSE](LICENSE)), enforced by automated supply-chain SPDX auditing (`scripts/check_licenses.py`).
