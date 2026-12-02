# Changelog

## [2.0.0] - 2026-12-01

### Added
- **5-Pillar Domain-Profiled Engine:** Packaged `src/shadowproof/` with `ewaste_cpcb_in`, `plastic_epr_in`, `battery_epr`, `carbon_mrv`, and `generic_field_audit` profiles plus `PluginRegistry`.
- **New Deterministic Checks:** `weather_scene`, `energy_balance` (kWh/t thermodynamic floor), `continuity` (serial gaps and timestamp clusters), `provenance` (C2PA Content Credentials verification), `tzfpy` global IANA timezone lookup, and 3-point interactive `shadow_caliper`.
- **Perceptual History & Geospatial Upgrades:** 8-way Dihedral D4 `pHash`, `dHash`, `BKTree` + `FastHashIndex`, ORB + RANSAC homography verification, Ray-Casting plant polygon geofence, and offline city reverse geocoder.
- **Cryptography & Archival Bundles:** RFC 8785 (JCS) canonical JSON digest, Ed25519 report signatures, optional `pyHanko` PAdES PDF signatures, and self-verifying `.spbundle.zip` export.
- **SQLite WAL & Blobs:** Replaced flat JSON persistence with `SQLiteCaseRepository` + `ContentAddressedBlobStore`, ZIP archive import (`POST /api/cases/import-zip`), ELA heatmaps, and signed human auditor overrides.
- **Multi-Backend Observers, CLI & MCP Server:** Pluggable `OllamaObserver`, `OpenAICompatObserver`, `RapidOcrSlipObserver`, `HumanReviewObserver`, `shadowproof` CLI, and `shadowproof-mcp` server.
- **Interactive Forensic Workstation & Vector PDF v2:** Dark ("Forensic Lab") & Light ("Archival Dossier") WCAG themes, Queue Sidebar, 5-Pillar Matrix, Guided Tour, Interactive Solar Observatory + Azimuth Compass + 3-Point Shadow Caliper, Mirror Curtain Studio + 64-bit XOR Matrix, Offline Spatial Radar + MapLibre GeoJSON, Slip & Energy Ledger, 6-Tab Evidence Inspector Drawer, WebCrypto `/capture` PWA, and pure-ReportLab vector charts in PDF reports.

## [1.1.0] - 2026-11-15
- Verified deterministic v1.1 baseline with 8 core checks, Gemini Flash cache, offline mode, and React workstation.
