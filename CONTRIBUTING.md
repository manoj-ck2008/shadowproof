# Contributing to SHADOWPROOF

Thank you for helping build an open, honest, MIT-licensed physical evidence screening engine.

## Core Design Rules

1. **Maintain Observation vs. Judgment Separation:** Vision models and OCR adapters under `src/shadowproof/observers/` must return structured JSON observations with confidence bounds. Pure deterministic functions under `src/shadowproof/checks/` own all thresholds and pass/warn/fail logic.
2. **Preserve Epistemic Humility:** Missing inputs must emit `info` (or `warn` solely for metadata completeness), never silently promote to `pass`. Heuristic sensors must cap at `warn`.
3. **AST Language Gate:** All PRs must pass `pytest backend/tests/test_language.py` cleanly without accusatory vocabulary (`fake`, `forged`, `fraud`, `tampered`, `verdict`, etc.).
4. **Offline Gate:** Core checks must pass with `OFFLINE_MODE=true` and non-loopback network sockets disabled (`pytest backend/tests/test_offline.py`).
5. **Permissive Dependencies:** All new Python and JavaScript dependencies must satisfy the MIT/Apache/BSD-compatible supply-chain gate (`python scripts/check_licenses.py`).

## Development Workflow

```bash
pytest -q
OFFLINE_MODE=true pytest backend/tests/test_offline.py -q
ruff check src backend tests benchmarks scripts
mypy src
cd frontend && npm test && npm run build
```
