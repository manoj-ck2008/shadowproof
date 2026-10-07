# PROGRESS

Project tracking log for SHADOWPROOF.

## 2026-10-07: Phase 2 Completed
- What works:
  - Structured AI observer schemas in `backend/app/ai/schemas.py`.
  - Prompts and versioning (`PROMPT_VERSION = 'v1'`) in `backend/app/ai/prompts.py`.
  - Config-drift resilient disk cache in `backend/app/ai/cache.py` with dual-lookup order.
  - OpenCV HSV heuristic scene classifier in `backend/app/ai/fallback.py`.
  - Production `GeminiObserver` in `backend/app/ai/client.py` with semaphore, retry, fallback model, and offline modes.
  - Synthetic demo data generator (`scripts/make_demo_data.py`) generating Case A (4 material contradictions), Case B (clean claim), Case C (test fixtures), and seed `demo_data/pool.json`.
  - All 5 physical and cryptographic demo data invariants verified and passing.
  - Pre-warmed cache script (`scripts/warm_cache.py`) and calibration tool (`scripts/calibrate_phash.py`).
  - Unit tests for AI cache, heuristic, and language compliance (`test_language.py` verifying no banned words in code).
- Missing / In Progress:
  - Starting Phase 3: Pipeline orchestration, CaseStore, report hash calculation & verify, and FastAPI REST/SSE endpoints.
- Open issues:
  - None.
