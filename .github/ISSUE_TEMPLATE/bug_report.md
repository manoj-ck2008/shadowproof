---
name: Bug report
about: Report a reproducible bug, calibration false-positive, or UI/API issue
title: "[Bug]: "
labels: bug
---

### Summary
A clear description of the unexpected behavior.

### Reproduction Steps
1. Command or UI step (`shadowproof audit ...`, `/api/...`, Demo Case, or browser viewport)
2. Environment (`OS`, `Python version`, `OFFLINE_MODE=true/false`)
3. Observed result vs expected physical/documentary constraint

### Calibration / Epistemic Checklist
- [ ] Does this affect offline reproducibility (`pytest backend/tests/test_offline.py`)?
- [ ] Does it emit `pass` when inputs are missing or heuristics are uncalibrated?
