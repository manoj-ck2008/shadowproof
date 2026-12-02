# SHADOWPROOF Threat Model & Epistemic Boundaries

## 1. Threat Actors & Attack Vectors Considered

| Vector | Adversarial Action | Detection Mechanism | Known Residual Limit |
| :--- | :--- | :--- | :--- |
| Clock Backdating | Altering EXIF `DateTimeOriginal` to stage off-hours photos as daylight shifts. | `sun_scene` solar altitude & azimuth vs shadow geometry (`Astral v3`). | Indoors or enclosed bays without exterior light bypass solar checks (`info`/`warn`). |
| Image Recycling | Re-using historical claim photos with horizontal mirroring, cropping, or 90-deg rotation. | 8-way Dihedral D4 `pHash` + `dHash` + `BK-Tree` + ORB RANSAC homography. | Heavy non-affine cropping (<30% area retained) can evade global perceptual hashes. |
| Weighbridge Alteration | Overstating `net_kg` without matching `gross_kg - tare_kg`, or duplicating serials. | `slip_math`, `tonnage_match`, `continuity`. | Synthetically consistent altered slips require cross-checking against `energy_balance`. |
| Telemetry Fabrication | Replicating consistent EXIF GPS/time across distant locations. | `geo` facility polygon check + inter-frame travel velocity (`speed_fail_kmh`). | Cleanly crafted synthetic EXIF strings without external ground truth require C2PA capture. |
| Utility Under-Reporting Bypass | Reporting high mechanical throughput without corresponding factory power bills. | `energy_balance` process-class electricity floor (`kWh/t`). | Unmetered captive solar or diesel generators must be audited on site (assumptions stated explicitly). |

## 2. Supply-Chain & Application Security Mitigations

- **Path Traversal Prevention:** All case/evidence/report endpoints validate canonical identifiers and `.resolve().is_relative_to(...)` against root artifact directories.
- **XXE / Zip-Slip Prevention:** Archive imports validate normalized relative paths and cap total uncompressed byte volume and file counts before extraction.
- **Image Bomb Defense:** Pillow enforces `Image.MAX_IMAGE_PIXELS = 50_000_000` across ingestion and ELA thumbnailing.
- **Privacy by Default (DPDP Act 2023 / GDPR):** EXIF headers are stripped before sending resized thumbnails to external remote VLM providers; air-gapped Ollama/vLLM and local `rapidocr` run strictly offline without outbound sockets.
- **No Uncalibrated Automated Adjudication:** Heuristics cap at `warn`; `info` never coerces to `pass`; human auditor overrides require explicit rationale and preserve a signed immutable audit record.
