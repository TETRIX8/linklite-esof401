"""LinkLite - a small URL shortener used for the ESOF401 final assignment."""
import html
import ipaddress
import socket
import sqlite3
import time
import urllib.error
import urllib.request
from contextlib import asynccontextmanager
from urllib.parse import urlsplit

from fastapi import FastAPI, HTTPException, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from prometheus_client import CONTENT_TYPE_LATEST, generate_latest
from pydantic import BaseModel, HttpUrl

from app import metrics, storage
from app.logging_setup import STUDENT_ID, STUDENT_NAME, get_logger

log = get_logger()
CHECK_TIMEOUT_SECONDS = 3


@asynccontextmanager
async def lifespan(_: FastAPI):
    storage.init()
    metrics.APP_INFO.info({"student": STUDENT_NAME, "student_id": STUDENT_ID})
    log.info("application started")
    yield
    log.info("application stopped")


app = FastAPI(title="LinkLite", lifespan=lifespan)


class NewLink(BaseModel):
    url: HttpUrl  # only valid http:// and https:// addresses are accepted


# --- Observability -----------------------------------------------------------
@app.middleware("http")
async def observe(request: Request, call_next):
    """Measure and log every request (except the ones made by the tools)."""
    start = time.perf_counter()
    status = 500
    try:
        response = await call_next(request)
        status = response.status_code
        return response
    except Exception:
        log.exception("unhandled error", extra={"ctx": {"path": request.url.path}})
        return JSONResponse({"error": "internal server error"}, status_code=500)
    finally:
        seconds = time.perf_counter() - start
        # Use the route template (/r/{code}), not the real path (/r/aB3xY9):
        # otherwise every short link would create a new time series.
        route = request.scope.get("route")
        path = getattr(route, "path", "unmatched")
        if path not in ("/metrics", "/health"):
            metrics.HTTP_REQUESTS.labels(request.method, path, str(status)).inc()
            metrics.HTTP_DURATION.labels(path).observe(seconds)
            log.info(
                "request handled",
                extra={"ctx": {
                    "method": request.method,
                    "path": request.url.path,
                    "status": status,
                    "duration_ms": round(seconds * 1000, 1),
                }},
            )


@app.exception_handler(RequestValidationError)
async def invalid_input(request: Request, exc: RequestValidationError):
    reason = exc.errors()[0]["msg"]
    log.warning("invalid input", extra={"ctx": {"path": request.url.path, "reason": reason}})
    return JSONResponse({"error": reason}, status_code=422)


@app.get("/health")
def health():
    try:
        storage.ping()
    except sqlite3.Error as exc:
        log.error("health check failed", extra={"ctx": {"reason": str(exc)}})
        return JSONResponse({"status": "error", "database": str(exc)}, status_code=503)
    return {"status": "ok", "database": "ok"}


@app.get("/metrics")
def metrics_page():
    return Response(generate_latest(), media_type=CONTENT_TYPE_LATEST)


# --- Application -------------------------------------------------------------
@app.post("/links", status_code=201)
def create_link(link: NewLink):
    url = str(link.url)
    code = storage.add(url)
    metrics.LINKS_CREATED.inc()
    log.info("link created", extra={"ctx": {"code": code, "url": url}})
    return {"code": code, "short_url": f"/r/{code}", "url": url}


@app.get("/r/{code}")
def follow_link(code: str):
    url = find_url(code)
    storage.count_click(code)
    metrics.REDIRECTS.inc()
    return RedirectResponse(url, status_code=307)


@app.get("/links/{code}/check")
def check_link(code: str):
    """Open the target page and report whether it still works (a slow request)."""
    url = find_url(code)
    try:
        if not is_public_host(urlsplit(url).hostname):
            log.warning("check refused: private address", extra={"ctx": {"code": code, "url": url}})
            raise HTTPException(400, "private addresses are not checked")
        request = urllib.request.Request(url, headers={"User-Agent": "LinkLite"})
        with urllib.request.urlopen(request, timeout=CHECK_TIMEOUT_SECONDS) as answer:
            return {"code": code, "url": url, "target_status": answer.status}
    except OSError as exc:  # DNS failure, refused connection, timeout, HTTP 4xx/5xx
        log.error("target is unreachable", extra={"ctx": {"code": code, "url": url, "reason": str(exc)}})
        raise HTTPException(502, "target is unreachable") from exc


@app.get("/", response_class=HTMLResponse)
def home():
    rows = "".join(
        f"<tr><td><a href='/r/{r['code']}'>/r/{r['code']}</a></td>"
        f"<td>{html.escape(r['url'])}</td><td>{r['clicks']}</td></tr>"
        for r in storage.latest()
    )
    return PAGE.format(name=html.escape(STUDENT_NAME), id=html.escape(STUDENT_ID), rows=rows)


def find_url(code: str) -> str:
    url = storage.get_url(code)
    if url is None:
        log.warning("unknown short code", extra={"ctx": {"code": code}})
        raise HTTPException(404, "short link not found")
    return url


def is_public_host(host: str) -> bool:
    """Stop /check from being used to reach internal services such as Loki."""
    addresses = {info[4][0] for info in socket.getaddrinfo(host, None)}
    return all(ipaddress.ip_address(a).is_global for a in addresses)


PAGE = """<!doctype html><html lang="en"><head><meta charset="utf-8"><title>LinkLite</title>
<style>body{{font:16px system-ui;max-width:760px;margin:40px auto;padding:0 16px;color:#1d2733}}
input{{width:70%;padding:9px;font-size:16px}}button{{padding:9px 16px;font-size:16px}}
table{{width:100%;border-collapse:collapse;margin-top:24px}}
td,th{{text-align:left;padding:8px;border-bottom:1px solid #d5dce3;word-break:break-all}}
footer{{margin-top:32px;color:#5b6875}}</style></head><body>
<h1>LinkLite</h1><p>Paste a long address and get a short one.</p>
<form id="f"><input id="u" type="url" placeholder="https://example.com/page" required>
<button>Shorten</button></form>
<table><tr><th>Short link</th><th>Target</th><th>Clicks</th></tr>{rows}</table>
<footer>ESOF401 Final Assignment - {name} - {id}</footer>
<script>document.getElementById("f").onsubmit=async e=>{{e.preventDefault();
await fetch("/links",{{method:"POST",headers:{{"Content-Type":"application/json"}},
body:JSON.stringify({{url:document.getElementById("u").value}})}});location.reload()}}</script>
</body></html>"""
