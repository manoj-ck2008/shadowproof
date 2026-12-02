### Summary
Describe what changed and which physical constraint, UI component, CLI/MCP tool, or documentation area is affected.

### Verification Checklist
- [ ] `pytest -q` passes
- [ ] `OFFLINE_MODE=true pytest backend/tests/test_offline.py -q` passes
- [ ] `pytest backend/tests/test_language.py -q` passes (AST epistemic neutrality gate)
- [ ] `ruff check src backend tests benchmarks scripts` & `mypy src` pass
- [ ] `python benchmarks/run_benchmarks.py --offline` passes
- [ ] `python scripts/check_licenses.py` passes (no GPL/AGPL/non-commercial additions)
- [ ] If frontend modified: `cd frontend && TZ=America/New_York npm test && npm run build` passes
