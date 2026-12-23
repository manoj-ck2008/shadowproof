"""FastAPI main application entrypoint with structlog, security headers, and optional bearer auth."""

from contextlib import asynccontextmanager
import hashlib
import hmac
import mimetypes
import os
import time
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel
import structlog

from shadowproof import __version__
from shadowproof.api import cases, demo, health, inspect as inspect_api, verify
from shadowproof.core.config import load_dotenv_safe
from shadowproof.core.paths import get_package_dir, get_root_dir
from shadowproof.observers.cache import DiskAICache
from shadowproof.observers.prompts import PROMPT_VERSION

load_dotenv_safe()

structlog.configure(
    processors=[
        structlog.processors.TimeStamper(fmt="iso"),
        structlog.processors.add_log_level,
        structlog.processors.JSONRenderer(),
    ]
)
logger = structlog.get_logger("shadowproof")

ROOT_DIR = get_root_dir()
_PKG_DIST = get_package_dir() / "frontend_dist"
FRONTEND_DIST = _PKG_DIST if _PKG_DIST.exists() else (ROOT_DIR / "frontend" / "dist")


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify demo cache presence on startup."""
    cache = DiskAICache()
    demo_dirs = [ROOT_DIR / "demo_data" / k for k in ("caseA", "caseB", "caseC", "caseD")]
    complete, missing = cache.verify_demo_completeness(demo_dirs, prompt_version=PROMPT_VERSION)
    if not complete:
        logger.warning(
            "demo_cache_incomplete",
            missing=missing,
            hint="Run 'python scripts/dev.py warm' to populate cache.",
        )
    else:
        logger.info("demo_cache_verified", prompt_version=PROMPT_VERSION)
    yield


app = FastAPI(
    title="SHADOWPROOF API",
    description="Forensic pre-audit engine for environmental and EPR claims.",
    version=__version__,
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


_SESSION_COOKIE = "sp_session"


def _compute_session_token(api_key: str) -> str:
    return hmac.new(api_key.encode("utf-8"), b"shadowproof-session-v1", hashlib.sha256).hexdigest()


class _AuthSessionRequest(BaseModel):
    api_key: str


@app.post("/api/auth/session", tags=["auth"])
async def create_auth_session(req: _AuthSessionRequest, request: Request):
    """Exchange API key for an HttpOnly SameSite=Strict session cookie (enables EventSource & <img>)."""
    expected_token = os.environ.get("SHADOWPROOF_API_KEY", "").strip()
    if not expected_token:
        return {"authenticated": True, "auth_required": False}
    if not hmac.compare_digest(req.api_key.strip(), expected_token):
        return JSONResponse(status_code=401, content={"detail": "Invalid API key"})
    resp = JSONResponse({"authenticated": True, "auth_required": True})
    resp.set_cookie(
        key=_SESSION_COOKIE,
        value=_compute_session_token(expected_token),
        httponly=True,
        samesite="strict",
        secure=request.url.scheme == "https",
        path="/",
        max_age=86400,
    )
    return resp


@app.delete("/api/auth/session", tags=["auth"])
async def delete_auth_session():
    """Clear the HttpOnly API session cookie."""
    resp = JSONResponse({"authenticated": False})
    resp.delete_cookie(key=_SESSION_COOKIE, path="/")
    return resp


@app.middleware("http")
async def request_context_and_security_middleware(request: Request, call_next):
    req_id = request.headers.get("X-Request-ID") or uuid.uuid4().hex[:12]
    expected_token = os.environ.get("SHADOWPROOF_API_KEY", "").strip()
    public_verify = os.environ.get("SHADOWPROOF_PUBLIC_VERIFY", "false").lower() in ("1", "true", "yes")
    path = request.url.path
    needs_auth = (
        bool(expected_token)
        and (
            (path.startswith("/api/") and path not in ("/api/health", "/api/config", "/api/auth/session"))
            or (path.startswith("/verify/") and not public_verify)
        )
    )
    if needs_auth:
        auth_hdr = request.headers.get("Authorization", "")
        expected_hdr = f"Bearer {expected_token}"
        cookie_val = request.cookies.get(_SESSION_COOKIE, "")
        expected_cookie = _compute_session_token(expected_token)
        bearer_ok = hmac.compare_digest(auth_hdr, expected_hdr)
        cookie_ok = bool(cookie_val) and hmac.compare_digest(cookie_val, expected_cookie)
        if not (bearer_ok or cookie_ok):
            return JSONResponse(status_code=401, content={"detail": "Unauthorized"})

    t0 = time.perf_counter()
    response = await call_next(request)
    elapsed_ms = round((time.perf_counter() - t0) * 1000.0, 2)

    response.headers["X-Request-ID"] = req_id
    response.headers["X-Content-Type-Options"] = "nosniff"
    response.headers["X-Frame-Options"] = "SAMEORIGIN"
    response.headers["Referrer-Policy"] = "same-origin"
    if path in ("/docs", "/docs/oauth2-redirect", "/redoc"):
        response.headers["Content-Security-Policy"] = (
            "default-src 'self' https://cdn.jsdelivr.net; img-src 'self' data: blob: https://fastapi.tiangolo.com; "
            "style-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; "
            "script-src 'self' 'unsafe-inline' https://cdn.jsdelivr.net; connect-src 'self'"
        )
    else:
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; img-src 'self' data: blob:; style-src 'self' 'unsafe-inline'; "
            "script-src 'self'; worker-src 'self' blob:; connect-src 'self'; frame-ancestors 'self'"
        )
    logger.info(
        "http_request",
        request_id=req_id,
        method=request.method,
        path=request.url.path,
        status=response.status_code,
        elapsed_ms=elapsed_ms,
    )
    return response


app.include_router(health.router, prefix="/api", tags=["health"])
app.include_router(health.well_known_router, tags=["well-known"])
app.include_router(demo.router, prefix="/api", tags=["demo"])
app.include_router(cases.router, prefix="/api", tags=["cases"])
app.include_router(inspect_api.router, prefix="/api", tags=["inspect"])
app.include_router(verify.router, tags=["verify"])

if FRONTEND_DIST.exists():
    mimetypes.add_type("application/javascript", ".mjs")
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}")
    async def serve_spa(full_path: str, request: Request):
        if full_path.startswith("api/") or full_path.startswith("verify/"):
            return HTMLResponse(status_code=404, content="Not found")
        if full_path:
            candidate = (FRONTEND_DIST / full_path).resolve()
            dist_resolved = FRONTEND_DIST.resolve()
            if candidate.is_file() and candidate.is_relative_to(dist_resolved):
                return FileResponse(str(candidate))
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
