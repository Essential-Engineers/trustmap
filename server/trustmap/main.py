"""TrustMap server: the public API (docs/SPEC.md section 2), dispute review and /license.

Logging rule (NFR-PR1): only method, path without query string, status and
duration. Uvicorn's access log is disabled at launch (--no-access-log) so
query strings (which contain looked-up numbers) never reach the logs.
"""
from __future__ import annotations

import hmac
import json
import logging
import os
import threading
import time
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from fastapi.staticfiles import StaticFiles

from .db import Database
from .license import PUBLIC_KEY_B64, InvalidLicense, LicenseManager
from .service import CFG, ApiError, Service

log = logging.getLogger("trustmap")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

LICENSE_EXEMPT = {"/health", "/license"}
TRUE = {"1", "true", "yes", "on"}
WEB_DIR = os.environ.get("WEB_DIR", str(Path(__file__).resolve().parents[2] / "app" / "dist"))


def create_app(db_path: str | None = None, public_key_b64: str | None = None,
               clock=time.time, background: bool = True, admin_key: str | None = None,
               web_dir: str | None = WEB_DIR, license_required: bool | None = None) -> FastAPI:
    """license_required (env LICENSE_REQUIRED, off by default): answer 403 LICENSE_EXPIRED until a
    valid licence signed with public_key_b64 (env LICENSE_PUBLIC_KEY) is installed."""
    db = Database(db_path or os.environ.get("DB_PATH", "trustmap.db"))
    admin_key = admin_key if admin_key is not None else os.environ.get("ADMIN_KEY", "")
    if license_required is None:
        license_required = os.environ.get("LICENSE_REQUIRED", "").strip().lower() in TRUE
    public_key_b64 = public_key_b64 or os.environ.get("LICENSE_PUBLIC_KEY") or PUBLIC_KEY_B64
    service = Service(db, clock=clock)
    licenses = LicenseManager(db, public_key_b64, clock=clock)
    stop = threading.Event()

    def rescore_loop():
        while not stop.wait(CFG["time"]["rescore_every_s"]):
            try:
                service.expire_disputes()
                service.rescore_all()
            except Exception:  # keep the loop alive; never log request data
                log.exception("rescore failed")

    @asynccontextmanager
    async def lifespan(_app):
        t = threading.Thread(target=rescore_loop, daemon=True) if background else None
        if t:
            t.start()
        yield
        stop.set()

    app = FastAPI(title="TrustMap", docs_url=None, redoc_url=None, openapi_url=None, lifespan=lifespan)
    app.state.service, app.state.licenses, app.state.db = service, licenses, db

    @app.exception_handler(ApiError)
    async def api_error(_req, exc: ApiError):
        return JSONResponse({"error": exc.code}, status_code=exc.status)

    web = Path(web_dir) if web_dir and Path(web_dir, "index.html").is_file() else None
    web_files = {"/" + f.name for f in web.iterdir() if f.is_file()} if web else set()

    def is_app_file(request: Request) -> bool:
        """The app's own files load even when the licence has expired, so it can show the expired screen."""
        path = request.url.path
        return web is not None and request.method in ("GET", "HEAD") and (
            path == "/" or path.startswith("/assets/") or path in web_files)

    @app.middleware("http")
    async def license_gate(request: Request, call_next):
        if license_required and request.method != "OPTIONS" and request.url.path not in LICENSE_EXEMPT \
                and not is_app_file(request) and not licenses.is_valid():
            return JSONResponse({"error": "LICENSE_EXPIRED"}, status_code=403)
        return await call_next(request)

    @app.middleware("http")
    async def safe_access_log(request: Request, call_next):
        start = time.perf_counter()
        response = await call_next(request)
        ms = (time.perf_counter() - start) * 1000
        log.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, ms)
        return response

    # Added last = outermost, so CORS headers are also on 403/429 replies.
    app.add_middleware(CORSMiddleware, allow_origins=["*"], allow_methods=["GET", "POST", "OPTIONS"],
                       allow_headers=["Content-Type", "X-Admin-Key"])

    def _no_constants(name):
        raise ValueError(f"{name} is not JSON")

    async def json_body(request: Request):
        try:   # Infinity / NaN are not JSON; Python would accept them
            return json.loads(await request.body() or b"null", parse_constant=_no_constants)
        except (ValueError, UnicodeDecodeError, RecursionError) as exc:
            raise ApiError(400, "INVALID_JSON") from exc

    @app.get("/health")
    def health():
        return {"ok": True}

    def client_ip(request: Request) -> str | None:
        """Behind Caddy the last X-Forwarded-For entry is the address Caddy saw; never logged."""
        fwd = request.headers.get("x-forwarded-for")
        return fwd.split(",")[-1].strip() if fwd else (request.client.host if request.client else None)

    @app.post("/reports", status_code=201)
    async def reports(request: Request):
        return service.submit_report(await json_body(request), client_ip(request))

    @app.get("/areas")
    def areas():
        return service.area_list()

    @app.get("/lookup")
    def lookup(type: str | None = None, value: str | None = None):
        return service.lookup(type, value)

    @app.get("/map")
    def map_(pincode: str | None = None, days: str | None = None, radius_km: str | None = None):
        return service.map(pincode, days, radius_km)

    @app.get("/alerts")
    def alerts(pincode: str | None = None):
        return service.alerts(pincode)

    @app.post("/challenges", status_code=201)
    async def challenges(request: Request):
        return service.challenge(await json_body(request))

    # Admin routes need the X-Admin-Key header (env ADMIN_KEY); without a key set they are off.
    def require_admin(request: Request) -> None:
        if not admin_key:
            raise ApiError(503, "ADMIN_DISABLED")
        if not hmac.compare_digest(request.headers.get("x-admin-key", "").encode(), admin_key.encode()):
            raise ApiError(401, "UNAUTHORIZED")

    @app.post("/admin/reset")
    def reset(request: Request):
        require_admin(request)
        return service.reset()

    @app.get("/admin/challenges")
    def admin_challenges(request: Request, status: str | None = None):
        require_admin(request)
        return service.admin_disputes(status)

    @app.post("/admin/challenges/{challenge_id}")
    async def admin_decide(challenge_id: str, request: Request):
        require_admin(request)
        return service.admin_decide(challenge_id, await json_body(request))

    @app.get("/license")
    def get_license():
        return {**licenses.status(), "required": license_required}

    @app.post("/license")
    async def post_license(request: Request):
        body = await json_body(request)
        try:
            licenses.install(body)
        except InvalidLicense:
            return JSONResponse({"error": "INVALID_LICENSE"}, status_code=400)
        return {**licenses.status(), "required": license_required}

    if web is not None:          # mounted last, so every API route above wins
        app.mount("/", StaticFiles(directory=web, html=True), name="web")
    return app


app = create_app() if os.environ.get("TRUSTMAP_NO_APP") != "1" else None
