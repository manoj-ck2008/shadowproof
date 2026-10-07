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
  - Phase 4 completed. Starting Phase 5: PDF generation, offline verification, and end-to-end acceptance.
- Open issues:
  - None.

## 2026-10-07: Phase 4 Completed
- What works:
  - Three-screen frontend architecture built with Vite, React 18, TypeScript, plain CSS tokens, IBM Plex fonts, Lucide icons, Zustand store:
    - Screen 1: Case Picker & Upload (demo case cards for Case A & B, custom case creation, drag-and-drop evidence upload, pre-audit start trigger).
    - Screen 2: Streaming Analysis & Results (SSE real-time stream in CANON_ORDER, headline banner with material inconsistency count, neutral chronological evidence timeline with badges, expandable finding cards with derivations and calculation badges, hand-written SVG Sun Curve chart, honest limitations notices).
    - Screen 3: Browser Report & Verification View (formal audit summary, 4 core question summary cards, full findings with formulas and thresholds, offline QR code, direct verification link, print/export triggers).
  - Production bundle compiled with zero type errors (`dist/index.html`, `dist/assets/`).
  - Language compliance test updated and passing for all frontend TypeScript and TSX files.
- Missing / In Progress:
  - Phase 5 completed. All acceptance criteria and verification gates met.
- Open issues:
  - None.

## 2026-10-07: Phase 5 Completed
- What works:
  - ReportLab Platypus PDF export in `backend/app/report/pdf.py`:
    - Clean cover banner, case overview table, executive audit status card.
    - 4 Core Forensic Questions summary table.
    - Detailed findings with step-by-step derivations and computation badges ([Computed], [AI reading, cached], etc.).
    - Mandatory verbatim disclaimers for sun_scene ("This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right.").
    - Evidence table with embedded thumbnail previews and SHA-256 hashes.
    - Offline QR code image linking to `/verify/{report_hash}` with canonical SHA-256 integrity display.
    - Latin-1 and ASCII safe typography (handling all mathematical symbols, angles, and hyphens without encoding errors).
  - API endpoint `GET /api/cases/{case_id}/report.pdf` streaming PDF attachment.
  - Browser report view in frontend wired with direct "Download PDF" action alongside browser printing.
  - Hermetic offline tests in `backend/tests/test_offline.py`:
    - `OFFLINE_MODE=true` enforced with external network connections strictly blocked.
    - Case A finishes in <= 2.0s, yielding exactly 4 material inconsistencies (`sun_scene`, `duplicate`, `slip_math`, `geo`), band HIGH.
    - Case B finishes in <= 2.0s, yielding 0 fails, 0 warns, band LOW ("No material inconsistency detected").
    - Cryptographic report verification returning MATCH on authentic report and MISMATCH on tampered records.
  - PDF verification tests in `backend/tests/test_pdf_verify.py` asserting PDF structure, text presence, and endpoint behavior.
  - 36 backend tests passing at 100%. Language compliance tests passing with zero banned words.
- Missing / In Progress:
  - None. Project implementation complete through Phase 5.
- Open issues:
  - Checkpoint reached: stopping and reporting as required by AGENTS.md rule 6.


