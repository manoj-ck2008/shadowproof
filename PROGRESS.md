# PROGRESS

Project tracking log for SHADOWPROOF.

## 2026-10-07: Phase 1 Completed
- What works:
  - Core domain models in `backend/app/core/models.py`.
  - Config loader in `backend/app/core/config.py`.
  - Band logic in `backend/app/core/bands.py` (material inconsistencies, warnings, LOW / REVIEW / HIGH labels).
  - All 8 forensic checks in `backend/app/checks/`:
    - `metadata.py` (EXIF timestamp and GPS extraction).
    - `editing.py` (software tag detection and timestamp difference).
    - `sun_scene.py` (astral solar calculations, elevation classification, decision table, mandatory disclaimers, sun curve).
    - `duplicate.py` (pHash, mirrored pHash, hamming distance, pool matching).
    - `geo.py` (Haversine plant proximity and route velocity feasibility).
    - `slips.py` (gross - tare = net weighbridge arithmetic and claim period checks).
    - `tonnage_match.py` (cumulative slip tonnage reconciliation against claimed volume).
    - `capacity.py` (monthly claim vs authorised plant processing capacity).
  - 21 unit tests passing across `backend/tests/` covering all check rules, decision tables, and pHash transform calibrations.
- Missing / In Progress:
  - Starting Phase 2: AI observer layer, schema, prompts, dual-lookup cache, OpenCV heuristic fallback, and synthetic demo data generator.
- Open issues:
  - None.
