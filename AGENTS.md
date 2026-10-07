# AGENTS.md: standing rules for SHADOWPROOF

SHADOWPROOF is a forensic pre-audit tool for e-waste recycling claims. It tests the evidence attached to a claim (photos, weighbridge slips, quantities) against physics, arithmetic, image reuse and place/time consistency, and shows the derivation of every contradiction. It is a hackathon demo (Hack4SDG, BMSCE). Demo reliability beats feature count.

## Read order and source of truth
1. Read SPEC.md (contracts, checks, API) and PLAN.md (phases, demo data, UI) completely before writing code. Use your file-view tool in chunks. Do not skim.
2. SPEC.md (incorporating Spec Patch v1.1) is the source of truth for field names, endpoints, thresholds and decision tables. Do not rename or "improve" them. If SPEC.md and PLAN.md disagree, SPEC.md wins.
3. Resume protocol: after any interruption or context loss, re-read this file, then PROGRESS.md, then the current phase in PLAN.md.

## Work loop (every phase)
1. Write a short plan for the phase (files to touch, tests to write).
2. Implement. Prefer small pure functions with type hints.
3. Run the phase's acceptance commands from PLAN.md. Fix until green. Never start the next phase while a gate is red.
4. Append a dated entry to PROGRESS.md (what works, what was cut, open issues) and `git commit -m "P<n>: <summary>"`.
5. If SPEC.md is ambiguous, pick the simplest reading, record it in DECISIONS.md and continue. Ask the human only for what only a human can supply (API key, demo photos).
6. Checkpoint: stop and report after P5, then wait.

## Engineering rules
- Cross-platform: write every script in Python (`scripts/dev.py`). No bash-only commands, no Makefile dependency. Use `pathlib`, open text files with `encoding="utf-8"`, call tools via `sys.executable -m`.
- Time zone: IST is a fixed offset, `timezone(timedelta(hours=5, minutes=30))`. Do not use `zoneinfo`.
- Determinism: every status is a pure function of normalized facts plus `config/thresholds.yaml`. A model never outputs a status. AI only produces observations (scene read, slip text), which are cached and labelled. No unit test may call the network.
- Offline: deterministic analysis and the whole demo must work with the network off. The frontend bundle loads no CDN assets, fonts, map tiles or remote images. `OFFLINE_MODE=true` means no network calls at all, and the AI client is never constructed.
- CPU-bound image work goes through `asyncio.to_thread`. A check that errors yields status `info` with "could not run: <reason>". The stream never crashes.
- Uploads: store as `{evidence_id}.jpg` or `.png`, never use client filenames in paths, accept JPEG and PNG only, 15 MB max each, verify with Pillow.
- Secrets: `.env` is git-ignored, ship `.env.example`. Demo data is synthetic only (the free-tier Gemini API may use inputs to improve Google products).
- No TODO stubs, no dead code, no placeholder text in the shipped UI. Subcommands for later phases may exit with "available from P<n>".

## Gemini rules (gemini-3.8-flash)
- Use `google-genai` with `client.aio.models.generate_content` and structured output (`response_mime_type="application/json"`, `response_schema`).
- Do not pass `temperature`, `top_p` or `top_k`. Gemini 3.x ignores them. Determinism comes from the schema plus the cache.
- Set `thinking_config=types.ThinkingConfig(thinking_level=...)` using `low`, `medium` or `high` only. `minimal` is rejected by 3.8 Flash. Send it to the primary model only.
- The cache key uses the SHA-256 of the original file bytes (not re-encoded bytes) so it survives a machine change.
- Never hand-edit cache files or thresholds to make a test pass. If a demo photo is not read as expected, report it so the human can replace the photo.
- Verify SDK call shapes against the official docs or `pip show google-genai`, and prove them with `scripts/ai_smoke.py` in P0 before building on them.

## Language rules (tests enforce them on findings)
- In findings (titles, summaries, derivation text) never write: fake, forged, forgery, fraud, fraudulent, tampered, doctored, fabricated, guilty, verdict, proves, unspoofable. Never state a conclusion about intent.
- Use: inconsistent, incompatible, contradiction, does not reconcile, needs a look, priority for review, priority for auditor review.
- Every finding states what was computed, what was observed, and which observation came from AI (step kind `ai`) versus calculation (`calc`).
- Every `fail` of `sun_scene` ends with: "This does not prove manipulation. It shows that the supplied timestamp and the observed lighting cannot both be right." Under it, one line of limits: "Assumes the device clock and the location are correct. Indoor or artificially lit scenes can differ."
- Every threshold is shown with its note: "Screening threshold, not a legal or forensic standard."
- The honest limit appears in the UI and the PDF: photo metadata can be edited; ShadowProof catches inconsistent or careless evidence, not skilled forgery; the stronger v2 is signed capture at source.
- Put no unverified real-world claim in the app. Refer to the 2026 Indian tax notice only as "allegations reported by Reuters".
- No em-dashes anywhere in user-facing text, documentation, or code comments.

## Frontend rules
Vite, React 18, TypeScript, plain CSS with design tokens. No Tailwind, no shadcn, no UI kit. Allowed packages: framer-motion, lucide-react, zustand, @fontsource/ibm-plex-sans, @fontsource/ibm-plex-mono. Draw charts as hand-written SVG. Sentence case, no ALL CAPS labels, no arrows on buttons, no numbered markers except real sequences. Respect `prefers-reduced-motion`. Status is never shown by color alone: always icon plus word.

## Never build
Auth, accounts, payments, multi-tenancy, mobile app, blockchain, CPCB or platform integrations, fleet or GPS tracking, real company data, face or licence-plate recognition, custom model training, "fraud probability" scores, a numeric risk score as primary metric, chatbot, RAG, vector DB, agent frameworks, admin portal, notifications, any screen beyond the three allowed screens.

## Commands
`python scripts/dev.py setup | demo-data | warm | run | test | verify-offline | ai-smoke`
Tests: `python -m pytest backend/tests -q`
