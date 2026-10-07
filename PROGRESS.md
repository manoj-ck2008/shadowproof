# PROGRESS

Project tracking log for SHADOWPROOF.

## 2026-10-07: Phase 3 Completed
- What works:
  - Atomic persistence layer in `backend/app/core/store.py` (`CaseStore`) handling isolated claim directories, asset uploads, thumbnails, and duplicate pool.
  - Cryptographic report hashing and verification in `backend/app/report/verify.py` (`compute_report_hash`, `verify_report_integrity`, `render_verify_html`).
  - Analysis pipeline in `backend/app/core/pipeline.py` executing checks concurrently and emitting SSE events in stable `CANON_ORDER`.
  - API routes:
    - `/api/health`: system and AI status, cache verification.
    - `/api/demo/cases` & `/api/demo/load/{key}`: Case A & Case B demo instantiation.
    - `/api/cases`: creation, multipart file upload with validation, thumbnail access, SSE analysis stream, and report fetching.
    - `/verify/{hash}`: public verification page and JSON integrity lookup (MATCH / MISMATCH).
  - 30 tests passing including full end-to-end integration pipeline tests on Case A and Case B.
- Missing / In Progress:
  - Starting Phase 4: Frontend implementation (Vite + React 18 + TypeScript + plain CSS design tokens + IBM Plex fonts + Lucide icons + Zustand), Case Picker & Upload, Streaming Results view, Browser Report view, and /verify.
- Open issues:
  - None.
