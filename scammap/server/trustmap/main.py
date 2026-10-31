"""TrustMap server entry point.

Logging rule (NFR-PR1): only method, path without query string, status and
duration. Uvicorn's access log is disabled at launch (--no-access-log) so
query strings (which contain looked-up numbers) never reach the logs.
"""
from __future__ import annotations

import logging
import time

from fastapi import FastAPI, Request

log = logging.getLogger("trustmap")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")

app = FastAPI(title="TrustMap", docs_url=None, redoc_url=None, openapi_url=None)


@app.middleware("http")
async def safe_access_log(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    ms = (time.perf_counter() - start) * 1000
    log.info("%s %s %s %.1fms", request.method, request.url.path, response.status_code, ms)
    return response


@app.get("/health")
def health():
    return {"ok": True}
