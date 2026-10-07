# SHADOWPROOF: SPEC v2 (Source of Truth with Patch v1.1 applied)

Hack4SDG, BMSCE, 7 Oct 2026.
Spec Patch v1.1 applied directly. Where patch and prior spec disagreed, patch v1.1 wins.

## 1. Product

**Positioning and language:**
SHADOWPROOF is a forensic pre-audit tool for e-waste EPR claims. It cross-checks the evidence attached to a claim (photos, weighbridge slips, quantities) against physical constraints, arithmetic, spatial-temporal consistency and image reuse, and shows the derivation of every contradiction it finds.

- All user-facing copy says "e-waste EPR claim". The code stays generic (Case, Evidence).
- The product's output is a contradiction with its derivation. The score is secondary.
- Banned words in user-facing strings: fake, forged, forgery, fraud, fraudulent, tampered, doctored, fabricated, guilty, unspoofable, proves, verdict.
  Use: inconsistent, incompatible, contradiction, priority for review, priority for auditor review.
- Every sun_scene finding, on screen and in the report, ends with this sentence verbatim: "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right." Under it, one line of limits: "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
- Never call the sun an unspoofable clock. The wording is: solar position gives an independent physical constraint against which a claimed capture time can be tested.
- Sun states in user-facing text: day, twilight (sun between -0.833 and -6 deg), and "sun more than 6 deg below the horizon". Do not call that last state plain "night".
- Every threshold shown in a derivation carries a basis line from config/thresholds.yaml: "Screening threshold, not a legal or forensic standard."
- Every derivation step carries a source tag, shown as a badge in the UI and in square brackets in the report: [Computed] for deterministic steps, [AI reading] for live Gemini output, [AI reading, cached], [Heuristic reading] for the OpenCV fallback, [Sidecar] for demo slip JSON. AI output never appears without its tag.

**Tagline:** Don't trust the certificate. Check the shadow.

**The four questions:**

| Question | Checks |
|---|---|
| Can the light and the time coexist? | sun_scene (hero), with metadata and editing as supporting signals |
| Can the numbers coexist? | slip_math, tonnage_match, capacity |
| Can the images coexist? | duplicate |
| Can the places and times coexist? | geo |

**Context:** Reuters reported on 30 Sep 2026 on an Indian tax notice dated 27 Aug 2026 alleging that three appliance makers relied on documents from a recycler that did no e-waste work, with about $714,000 in tax credits wrongly claimed. These are allegations, and the companies said they would respond or cooperate. ShadowProof is inspired by that case. It does not analyse it and holds no data about it.

**Users:** Registered environmental auditors, brand compliance teams, regulator field officers.

**What it is not:**
- Not a fraud verdict. Output is "priority for auditor review" with the derivation shown.
- Not a traceability or compliance platform. It stress-tests whatever evidence any platform collects.
- Not a deepfake detector. Physics, arithmetic and hashes decide. AI only reads scenes and slips.

**Honest limit:** Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, not skilled forgery. The stronger v2 is signed capture at source.

**Hard guarantees:**
1. No status is produced by a model. Models produce observations (scene read, slip text). Pure rules produce statuses.
2. Observations are cached, labelled (`ai_live`, `ai_cached`, `heuristic`, `sidecar`) and visible in every derivation.
3. The heuristic fallback can never produce a fail. Fresh uploads with AI offline or failed cap sun_scene at warn with derivation stating: "Scene read by heuristic; a fail needs an AI reading."
4. Deterministic analysis needs no network. No real company data, no accounts, no external API except the optional Gemini call.
5. Every finding shows numbered derivation steps. Every threshold is labelled a screening threshold.

## 2. Demo Success Criteria

1. Case A: deterministic analysis with cached AI finishes in 2 s or less (elapsed_ms, server time), network off.
2. Case A yields exactly 4 material inconsistencies (sun_scene, duplicate, slip_math, geo), including the hero sun conflict with its derivation and the required disclaimer.
3. Case B: zero fails, zero warns, headline "No material inconsistency detected".
4. Offline equals online. pytest sets OFFLINE_MODE=true, blocks network access, and checks A and B give the same findings.
5. Repeatable. Analyse A, B, A, B, B in sequence, including reloading through /demo/load. Every run returns the same findings as the first.
6. Live mode: with AI failing, badge shows, deterministic checks complete, sun_scene capped at warn.
7. Report page renders offline. /verify shows MATCH, and altering one byte of the stored report makes it show MISMATCH.
8. The pHash test set passes. Language test passes.

## 3. Scope & Priorities

Priority tiers:
1. **Must.** metadata, sun_scene, duplicate, geo, slip_math. Streaming results screen. Case A and Case B data. Committed AI cache. Full offline run.
2. **Should.** Evidence timeline. tonnage_match. Browser report page and /verify.
3. **Could.** editing, capacity, PDF, Case C fixtures.

Changes to individual checks:
- editing never returns fail. Software tag or modified-time gap yields at most warn, titled "Metadata signal: ...".
- capacity stays as written in spec. Case A's claim sits near the limit (about 90 percent, status info).
- Keep duplicate check's pool comparison against demo_data/pool.json. Demo cases never write to the pool. User cases may append.
- Add optional `time: Optional[str]` to SlipFields/WeighSlip (HH:MM if printed).
- GET /demo/cases returns Case A and Case B only. Case C loads through /demo/load/caseC.

## 4. Stack

- Backend: Python 3.11+, FastAPI, Uvicorn, Pydantic v2, sse-starlette, python-multipart
- Forensics: Pillow, piexif, astral, imagehash, opencv-python, numpy
- AI: google-genai, default `gemini-3.8-flash`, fallback `gemini-3.5-flash-lite`
- PDF: reportlab (Platypus), qrcode[pil]
- Config: pyyaml, python-dotenv
- Tests: pytest, httpx, pypdf
- Frontend: Vite, React 18, TypeScript, plain CSS tokens, framer-motion, lucide-react, zustand, IBM Plex Sans & Mono fonts
- Storage: JSON files plus disk through CaseStore class. SHA-256 keyed AI cache on disk
- Serving: FastAPI serves frontend/dist. Single process

## 5. Config

`config/thresholds.yaml`:
```yaml
screening_note: "Screening threshold, not a legal or forensic standard."
sun:
  day_min_elev_deg: -0.833
  twilight_min_elev_deg: -6.0
  ai_min_confidence: 0.7
geo:
  plant_pass_m: 150
  plant_warn_m: 500
  speed_warn_kmh: 80
  speed_fail_kmh: 120
  min_leg_seconds: 60
duplicate:
  same_max_bits: 6
  near_max_bits: 12
slip:
  tolerance_kg: 20
tonnage:
  pass_rel: 0.05
  warn_rel: 0.15
capacity:
  pass_below: 0.85
  fail_above: 1.0
editing:
  modified_gap_seconds: 60
  editor_keywords: [photoshop, lightroom, gimp, snapseed, canva, picsart, pixlr, affinity, paint.net]
band:
  high_min_inconsistencies: 2
  review_min_warnings: 2
labels:
  LOW: "No material inconsistency detected"
  REVIEW: "Review recommended"
  HIGH: "Priority review"
```

`config/weights.yaml`:
```yaml
note: "Review priority score. A triage ordering aid, not a probability."
weights:
  sun_scene: 30
  duplicate: 25
  slip_math: 25
  geo: 20
  tonnage_match: 15
  capacity: 10
  metadata: 5
  editing: 5
```

## 6. Data Contracts

```python
from datetime import datetime
from typing import Any, Literal, Optional
from pydantic import BaseModel, Field

CheckId = Literal['metadata','editing','sun_scene','duplicate','geo','slip_math','tonnage_match','capacity']
Status = Literal['pass','warn','fail','info']
Source = Literal['deterministic','ai_live','ai_cached','heuristic','sidecar']
CANON_ORDER = ['metadata','editing','sun_scene','duplicate','geo','slip_math','tonnage_match','capacity']
QUESTION_OF = {
    'sun_scene': 'light', 'metadata': 'light', 'editing': 'light',
    'duplicate': 'images',
    'geo': 'places_times',
    'slip_math': 'numbers', 'tonnage_match': 'numbers', 'capacity': 'numbers'
}

class Case(BaseModel):
    id: str
    name: str
    recycler: str
    plant_lat: float
    plant_lon: float
    capacity_t_per_month: float
    claimed_monthly_t: float
    claimed_bundle_t: float
    period: str
    synthetic: bool = True
    origin: Literal['demo','user'] = 'user'
    demo_key: Optional[str] = None
    created_at: datetime

class ExifInfo(BaseModel):
    taken_local: Optional[datetime] = None
    tz_assumed: bool = True
    lat: Optional[float] = None
    lon: Optional[float] = None
    software: Optional[str] = None
    make: Optional[str] = None
    model: Optional[str] = None
    modified: Optional[datetime] = None

class SlipFields(BaseModel):
    slip_no: Optional[str] = None
    date: Optional[str] = None
    time: Optional[str] = None
    vehicle_no: Optional[str] = None
    gross_kg: Optional[float] = None
    tare_kg: Optional[float] = None
    net_kg: Optional[float] = None
    material: Optional[str] = None
    legible: bool = True
    confidence: float = 0.0

class Evidence(BaseModel):
    id: str
    case_id: str
    kind: Literal['photo','slip']
    role: Optional[Literal['truck_in','truck_out','yard','weighbridge','gate']] = None
    filename: str
    sha256: str
    phash: Optional[str] = None
    phash_mirror: Optional[str] = None
    exif: Optional[ExifInfo] = None
    slip: Optional[SlipFields] = None
    slip_source: Optional[Source] = None

class Step(BaseModel):
    text: str
    kind: Literal['input','calc','ai','assumption','rule','result']
    tag: Optional[str] = None

class CheckResult(BaseModel):
    id: CheckId
    question: Literal['light','numbers','images','places_times']
    scope: Literal['item','case']
    evidence_ids: list[str] = Field(default_factory=list)
    status: Status
    title: str
    summary: str
    derivation: list[Step]
    data: dict[str, Any] = Field(default_factory=dict)
    source: Source = 'deterministic'
    threshold_note: Optional[str] = None

class CaseReport(BaseModel):
    case: Case
    evidence: list[Evidence]
    results: list[CheckResult]
    material_inconsistencies: int
    material_checks: list[CheckId]
    warnings: int
    band: Literal['LOW','REVIEW','HIGH']
    band_label: str
    ai_status: Literal['live','cached','heuristic','off']
    thresholds: dict[str, Any]
    generated_at: datetime
    elapsed_ms: int
    report_hash: str
```

## 7. Checks

### 7.1 metadata
- EXIF extraction with Pillow and piexif.
- Time and GPS both present: pass. Either missing: warn. Never fail.

### 7.2 editing
- If software tag matches editor keywords: warn ("Metadata signal: editing software tag present").
- If modified differs from taken_local by > 60s: warn ("Metadata signal: modification time differs from capture time").
- Otherwise pass. Never fail.

### 7.3 sun_scene (hero)
- Input: aware capture time (IST) and lat/lon. If no GPS, assume plant coords and record assumption step.
- Calculation: astral Observer elevation and sun events.
  day: elev >= -0.833 deg.
  twilight: -6.0 <= elev < -0.833 deg.
  sun more than 6 deg below horizon: elev < -6.0 deg.
- Decision:
  If AI read daylight with hard shadows and elev < -6.0: fail.
  If AI read daylight with hard shadows and twilight: fail.
  If heuristic read: capped at warn with "Scene read by heuristic; a fail needs an AI reading."
  Every fail ends with: "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right."
  Under it: "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
- Sun curve data: `sun_curve` list of `[minutes_since_midnight, elevation_deg]` every 10 min.

### 7.4 duplicate
- pHash (64-bit) for normal and horizontal mirror.
- Hamming distance <= 6: fail (same image). 7 to 12: warn (near-duplicate).
- Compare intra-case and against `demo_data/pool.json`.
- Pool rules: Demo cases never write to pool. User cases may append on analysis. Self-match ignored.

### 7.5 geo
- Plant distance per photo: <= 150m pass, <= 500m warn, > 500m fail.
- Travel feasibility: speed > 120 km/h fail, > 80 km/h warn, else pass.

### 7.6 slip_math
- Math: diff = gross_kg - tare_kg - net_kg.
- If abs(diff) > tolerance (20 kg): fail.
- If arithmetic passes but date outside period: warn.
- AI offline and no reading: info.

### 7.7 tonnage_match
- Sum of net weights compared to claimed_bundle_t.
- Relative difference <= 5%: pass. <= 15%: warn. > 15%: fail.

### 7.8 capacity
- claimed_monthly_t / capacity_t_per_month.
- < 0.85 pass. 0.85 to 1.0 info ("near authorised limit"). > 1.0 fail.

## 8. AI Layer & Cache
- Cache lookup order:
  (a) exact key: sha256 + task + PROMPT_VERSION + model
  (b) any entry with sha256 + task + PROMPT_VERSION, whatever model produced it.
- Startup check: verifies demo_data/caseA and caseB cache entries exist for PROMPT_VERSION.
- Fallback: OpenCV HSV heuristic for scene; sidecar JSON for demo slips; info for user slips when AI offline.

## 9. Report Hash & Verify
- Report hash: SHA-256 of canonical JSON (sort_keys=True, separators=(',', ':')) of CaseReport without `report_hash`.
- Save under `data/reports/{hash}.json`.
- Route `/verify/{hash}` verifies hash matches report content: returns MATCH or MISMATCH.
