# SHADOWPROOF Epistemic & Forensic Methodology (v2.0)

## 1. Core Epistemic Principle: Observation vs. Judgment

SHADOWPROOF separates **sensor observation** from **deterministic evaluation**:

1. **Observers (`src/shadowproof/observers/`):** Vision-language models (Gemini, Ollama, OpenAI-compatible vLLM) and OCR engines emit strictly structured observations (`SceneAnalysis`, `SlipFields`) with explicit confidence bounds (`0.0..1.0`). They never emit audit bands or accusations.
2. **Evaluators (`src/shadowproof/checks/`):** Pure, deterministic Python functions compare independent physical, spatial, photometric, and arithmetic constraints.

## 2. Five Forensic Pillars (12 Deterministic Checks)

| Pillar | Check ID | Constraint Verified | Heuristic / Missing Input Guard |
| :--- | :--- | :--- | :--- |
| 1. Light & Weather | `sun_scene` | Astronomical solar altitude & azimuth (`Astral v3`) vs observed outdoor daylight/shadow cues. | Unclear scenes emit `info`; HSV heuristics cap at `warn`. |
| 1. Light & Weather | `metadata` | EXIF timestamps, GPS presence, and camera software tags. | Missing fields emit `warn` for completeness without penalizing geometry. |
| 1. Light & Weather | `editing` | Image editing software traces and EXIF modification deltas. | Informational traces never escalate alone without context. |
| 1. Light & Weather | `weather_scene` | Historical meteorological precipitation/sky state vs scene illumination. | Unqueried/offline skips cleanly as `info`. |
| 2. Numbers & Energy | `slip_math` | Weighbridge conservation of mass (`Gross - Tare = Net`). | Illegible or low-confidence OCR caps at `warn` or `info`. |
| 2. Numbers & Energy | `tonnage_match` | Sequential sum of weighbridge net weights vs claimed bundle tonnage. | Requires legible slip data. |
| 2. Numbers & Energy | `capacity` | Claimed monthly output vs permitted plant capacity. | `<85%` pass, `85-100%` info (near limit), `>100%` fail. |
| 2. Numbers & Energy | `energy_balance` | Monthly utility electricity (`kWh/t`) vs physical process floor bounds. | Skips honestly as `info` when utility bills or process class are absent. |
| 2. Numbers & Energy | `continuity` | Weighbridge slip serial progression and duplicate timestamp clusters. | Skips as `info` with <2 slips. |
| 3. Image History | `duplicate` | 8-way Dihedral D4 `pHash` + `dHash` + `BK-Tree` + OpenCV ORB RANSAC homography. | Requires multi-signal confirmation (`ORB >= 25` or strong pHash+dHash). |
| 4. Places & Times | `geo` | Facility geofence polygon / Haversine radius + device-aware transit speed (`1.25x` road tortuosity). | Distinct camera models cap rapid jumps at `warn`. |
| 5. Digital Provenance | `provenance` | Cryptographic C2PA Content Credentials (`c2pa-python`) signature validation. | Absent manifest emits `info` (never penalizes non-C2PA cameras). |

## 3. Canonical Integrity & Archiving

Every audit report hashes via cross-language **RFC 8785 (JSON Canonicalization Scheme)** using SHA-256 and signs with the operator's **Ed25519** keypair. All artifacts package into `.spbundle.zip` for long-term offline verification.
