# Architectural & Implementation Decisions

Record of decisions made when resolving ambiguities or trade-offs in SHADOWPROOF.

## 2026-10-07
- Decision: Spec Patch v1.1 takes precedence over SPEC v2 wherever any detail conflicts.
- Decision: Pure deterministic calculations run entirely offline with IST timezone offset fixed at +05:30 without external tz database dependency.
- Decision: AI cache lookup uses exact key first (sha256 + task + PROMPT_VERSION + model), then falls back to any model key (sha256 + task + PROMPT_VERSION) to protect against config drift.
- Decision: All user-facing copy uses "e-waste EPR claim", never accusatory or legalistic terminology.
