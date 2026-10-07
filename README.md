# SHADOWPROOF

Forensic pre-audit engine for e-waste EPR claims.

**Tagline:** Don't trust the certificate. Check the shadow.

## Overview
SHADOWPROOF cross-checks evidence attached to an e-waste EPR claim (photos, weighbridge slips, claimed tonnages) against physical constraints, document arithmetic, spatial-temporal consistency, and image reuse. It outputs contradictions alongside step-by-step derivations explaining every inconsistency.

## The Four Questions
1. **Can the light and the time coexist?** `sun_scene` (hero check), supported by `metadata` and `editing`.
2. **Can the numbers coexist?** `slip_math`, `tonnage_match`, `capacity`.
3. **Can the images coexist?** `duplicate` (perceptual hashing intra-case and against historical seed pool).
4. **Can the places and times coexist?** `geo` (plant radius and route velocity feasibility).

## Honest Limit
Photo metadata can be edited. ShadowProof catches inconsistent or careless evidence, not skilled forgery. The stronger v2 standard is cryptographically signed capture at source.

## Commands
All tasks run through `scripts/dev.py` across Windows, macOS, and Linux:
- `python scripts/dev.py setup`: prepare folders and install requirements
- `python scripts/dev.py demo-data`: build synthetic demo datasets with assertions
- `python scripts/dev.py warm`: pre-warm cache for demo evidence
- `python scripts/dev.py run`: launch FastAPI server on port 8000
- `python scripts/dev.py test`: execute pytest test suite
- `python scripts/dev.py verify-offline`: run complete offline verification suite
- `python scripts/dev.py ai-smoke`: verify Gemini SDK call or confirm offline status

## Decisions & Deviations
- **Spec Patch v1.1 Precedence**: Wherever the original spec and Spec Patch v1.1 differed, Spec Patch v1.1 was adopted.
- **Fixed Offset IST**: All datetime calculations use fixed UTC+05:30 offset without external zoneinfo dependency for determinism across platforms.
- **Language Boundaries**: Banned terms (fake, forged, fraud, etc.) are strictly avoided in user-facing findings, replaced with neutral forensic terms (inconsistent, incompatible, contradiction).
- **Dual Cache Lookup**: Cache hits check exact model key first, then fall back to any model key matching `sha256 + task + PROMPT_VERSION` to prevent config drift from breaking offline demos.
