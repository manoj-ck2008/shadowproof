"""FastAPI main application entrypoint."""

from contextlib import asynccontextmanager
import logging
import os

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from fastapi.staticfiles import StaticFiles

from shadowproof.api import cases, demo, health, verify
from shadowproof.core.paths import get_root_dir
from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.prompts import PROMPT_VERSION

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("shadowproof")

ROOT_DIR = get_root_dir()
FRONTEND_DIST = ROOT_DIR / "frontend" / "dist"


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify demo cache presence on startup."""
    cache = DiskAICache()
    demo_dirs = [ROOT_DIR / "demo_data" / "caseA", ROOT_DIR / "demo_data" / "caseB"]
    complete, missing = cache.verify_demo_completeness(demo_dirs, prompt_version=PROMPT_VERSION)
    if not complete:
        logger.warning(
            f"DEMO CACHE INCOMPLETE! Missing cached readings for: {', '.join(missing)}. "
            "Run 'python scripts/dev.py warm' to populate cache."
        )
    else:
        logger.info(f"Demo cache verified: all Case A and Case B entries present for {PROMPT_VERSION}.")
    yield


app = FastAPI(
    title="SHADOWPROOF API",
    description="Forensic pre-audit engine for environmental and EPR claims.",
    version="2.0.0-dev",
    lifespan=lifespan,
)

raw_cors = os.environ.get("CORS_ORIGINS", "http://localhost:3000,http://localhost:8000")
cors_origins = [o.strip() for o in raw_cors.split(",") if o.strip()]
allow_creds = "*" not in cors_origins

app.add_middleware(
    CORSMiddleware,
    allow_origins=cors_origins,
    allow_credentials=allow_creds,
    allow_methods=["*"],
    allow_headers=["*"],
)

app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(demo.router, prefix="/api", tags=["demo"])
app.include_router(cases.router, prefix="/api", tags=["cases"])
app.include_router(verify.router, tags=["verify"])

if FRONTEND_DIST.exists():
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str, request: Request):
        if full_path.startswith("api/") or full_path.startswith("verify/"):
            return HTMLResponse(status_code=404, content="Not found")
        index_file = FRONTEND_DIST / "index.html"
        if index_file.exists():
            return FileResponse(str(index_file))
        return HTMLResponse(content="<h1>SHADOWPROOF Backend Running</h1><p>Frontend dist not built yet.</p>")
else:
    @app.get("/")
    async def root():
        return {
            "name": "SHADOWPROOF API",
            "tagline": "Don't trust the certificate. Check the shadow.",
            "status": "ready",
            "docs": "/docs",
        }
