# Architectural & Implementation Decisions

Record of architectural decisions made when resolving trade-offs in SHADOWPROOF.

## Decisions
- Pure deterministic calculations run entirely offline with IST timezone offset fixed at `+05:30` without external tz database dependency.
- AI cache lookup uses exact key first (`sha256 + task + PROMPT_VERSION + model`), then falls back to any model key matching (`sha256 + task + PROMPT_VERSION`) to protect against configuration drift.
- All user-facing copy uses neutral forensic language ("e-waste EPR claim", "material inconsistency"), avoiding accusatory or legalistic terminology.
