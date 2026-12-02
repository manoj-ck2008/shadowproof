# SHADOWPROOF v2.0 Architecture Overview

## Layered Package Design (`src/shadowproof/`)

```
src/shadowproof/
├── core/         # Models, band arithmetic, domain profile loader, plugin registry, 2-stage pipeline
├── observers/    # Pluggable Observer Protocol: Gemini, Ollama, OpenAI-compat, RapidOCR, HSV Fallback, DiskAICache
├── checks/       # Pure deterministic constraints: solar, weather, dihedral pHash/ORB, geo/PIP, slips, energy, C2PA
├── storage/      # Storage Protocol, SQLite WAL repository, content-addressed SHA-256 blob store
├── crypto/       # RFC 8785 (JCS) canonicalizer, Ed25519 signing, optional pyHanko PAdES, .spbundle.zip archive
├── report/       # ReportLab vector PDF v2 + charts, offline HTML integrity check page
├── api/          # FastAPI server, SSE streaming analysis, inspection endpoints (ELA, overrides, shadow caliper)
├── cli/          # Typer CLI (audit, verify, serve, keygen, profiles, mcp)
└── mcp/          # Model Context Protocol server exposing forensic tools to autonomous agents
```

## Two-Stage Concurrency Pipeline

1. **Stage 1 (`hydrate_observations`):** Concurrent bounded execution (`asyncio.Semaphore(4)`) queries the configured observer chain (`Auditor Override -> Local Cache -> Configured AI/OCR Observer -> HSV Heuristic Fallback`) and strips EXIF before any remote VLM inference.
2. **Stage 2 (`evaluate_checks`):** Runs pure deterministic checks sequentially across the enabled profile checks (`12 checks` grouped across `5 Forensic Pillars`), writes reproducible artifacts, and seals the output through RFC 8785 Canonical JSON + Ed25519 signature.
