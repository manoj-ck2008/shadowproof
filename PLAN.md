# SHADOWPROOF: Implementation Plan

Engineering plan divided into phases P0 through P5 with gates and acceptance criteria.
Hackathon demo reliability beats feature count.

## Phase 0: Foundations & Environment
- Target: Repo skeleton, dependencies lock, configs, CLI dev helper, AI smoke test.
- Tasks:
  1. Setup config files: `config/thresholds.yaml`, `config/weights.yaml`, `.env.example`, `.gitignore`, `pytest.ini`.
  2. Implement `scripts/dev.py` supporting `setup`, `demo-data`, `warm`, `run`, `test`, `verify-offline`, `ai-smoke`.
  3. Implement `scripts/ai_smoke.py` verifying SDK with `gemini-3.8-flash` or offline fallback.
- Gate: `python scripts/dev.py test` runs pytest successfully.

## Phase 1: Core Domain, Pure Checks & Unit Tests
- Target: Pure deterministic functions for all 8 checks, data contracts, bands calculation.
- Tasks:
  1. `backend/app/core/models.py`: Pydantic models (Case, Evidence, ExifInfo, SlipFields, Step, CheckResult, CaseReport).
  2. `backend/app/core/config.py`: typed configuration loader for thresholds and weights.
  3. `backend/app/core/bands.py`: pure band logic (material inconsistencies, warnings, LOW/REVIEW/HIGH).
  4. `backend/app/checks/`:
     - `common.py`: IST timezone helper, derivation step builder with source tags.
     - `metadata.py`: EXIF extraction, time/GPS validation (pass/warn, never fail).
     - `editing.py`: software tag and modification time delta (pass/warn, never fail).
     - `sun_scene.py`: astral solar elevation and decision table, sun_curve generator, required disclaimers.
     - `duplicate.py`: pHash and mirrored pHash hamming distances, intra-case and pool comparison.
     - `geo.py`: haversine distance to plant and leg travel speed calculations.
     - `slip_math.py`: weighbridge arithmetic (gross - tare = net), period validation.
     - `tonnage_match.py`: sum of net weights vs claimed bundle tonnage.
     - `capacity.py`: monthly claim vs monthly capacity ratio.
  5. Unit tests:
     - `test_exif.py`, `test_editing.py`, `test_sun.py`, `test_geo.py`, `test_slips.py`, `test_bands.py`, `test_dup.py`.
- Gate: `pytest backend/tests/test_sun.py backend/tests/test_bands.py backend/tests/test_slips.py backend/tests/test_geo.py backend/tests/test_dup.py` all green.

## Phase 2: AI Observer Layer, Heuristic Fallback & Demo Data
- Target: Gemini structured observer with disk caching, resilient lookup, OpenCV heuristic, demo data generation.
- Tasks:
  1. `backend/app/ai/schemas.py`: `SceneAnalysis` schema with Pydantic validation.
  2. `backend/app/ai/prompts.py`: Scene and weighbridge prompts, `PROMPT_VERSION = 'v1'`.
  3. `backend/app/ai/cache.py`: disk cache keyed by `sha256 + task + PROMPT_VERSION`, dual-lookup (exact model or any model).
  4. `backend/app/ai/fallback.py`: OpenCV HSV heuristic scene classifier (capped at warn).
  5. `backend/app/ai/client.py`: `Observer` protocol, Gemini async client with rate-limiting and fallback.
  6. Demo fixtures & data generator:
     - `scripts/make_demo_data.py`: generate synthetic Case A, Case B, Case C images and sidecars, assert astral solar elevations, pHash invariants, and seed `demo_data/pool.json`.
     - `scripts/calibrate_phash.py`: pHash distance calibration tool.
     - `scripts/warm_cache.py`: populate `demo_data/cache/` for demo cases.
  7. Tests:
     - `test_ai_cache.py`, `test_heuristic.py`, `test_language.py`.
- Gate: `python scripts/dev.py demo-data` exits 0 with all assertions satisfied. Tests green.

## Phase 3: Pipeline, Storage, Verification & Backend API
- Target: Concurrent pipeline, CaseStore, report hash calculation, verification, and FastAPI endpoints.
- Tasks:
  1. `backend/app/core/store.py`: atomic file storage for cases, evidence files, thumbnails, reports.
  2. `backend/app/core/pipeline.py`: async orchestration of checks in CANON_ORDER with SSE emissions.
  3. `backend/app/report/verify.py`: canonical JSON hashing and hash verification.
  4. `backend/app/api/`:
     - `health.py`: system health and AI status.
     - `demo.py`: GET /api/demo/cases, POST /api/demo/load/{key}.
     - `cases.py`: POST /api/cases, POST /api/cases/{id}/evidence, GET analyze stream, GET report, GET thumbnail.
     - `verify.py`: GET /verify/{hash} HTML and JSON verification endpoint.
     - `main.py`: FastAPI app with static mount and CORS/SPA support.
  5. Tests:
     - `test_pipeline_demo.py`, `test_report_hash.py`, `test_api.py`.
- Gate: API tests pass, Case A analysis finishes with exactly 4 material inconsistencies.

## Phase 4: Frontend Development
- Target: 3 clean, responsive screens (Case Picker & Upload, Streaming Results, Report View).
- Tasks:
  1. Setup Vite + React + TypeScript in `frontend/`.
  2. Design tokens in CSS (`tokens.css`, `base.css`) using IBM Plex Sans and IBM Plex Mono.
  3. Components:
     - Header with live AI / offline badge.
     - Case Picker & Upload modal/screen.
     - Headline band with material inconsistency count and check chips.
     - Evidence timeline with neutral time gap badges and red markers on conflicting items.
     - Derivation cards with source badges ([Computed], [AI reading, cached], etc.).
     - Interactive SVG solar elevation curve with capture minute marker.
     - Collapsed review priority score breakdown.
     - Browser report screen (`/report/:id`) with print-friendly layout and QR code.
     - Verification badge and link.
  4. Build production bundle into `frontend/dist`.
- Gate: Frontend builds cleanly (`npm run build`), served by FastAPI.

## Phase 5: End-to-End Validation, PDF Report & Acceptance Gates
- Target: All acceptance criteria met, offline tests passing, PDF generation.
- Tasks:
  1. `backend/app/report/pdf.py`: ReportLab Platypus PDF export with QR code and Latin-1 safe characters.
  2. `backend/tests/test_pdf_verify.py`: test PDF generation and verification.
  3. `backend/tests/test_offline.py`: offline mode test with network socket blocked.
  4. Full acceptance run:
     - Case A: finishes in <= 2s offline, 4 material inconsistencies.
     - Case B: 0 fails, 0 warns, "No material inconsistency detected".
     - Language tests pass (no banned words).
     - /verify returns MATCH for authentic report, MISMATCH for altered report.
- Gate: Complete test suite green. Stop and report for checkpoint.
