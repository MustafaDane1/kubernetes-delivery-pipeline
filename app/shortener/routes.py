"""HTTP endpoints of the URL shortener."""

import logging
import random
import time
from urllib.parse import urlsplit

from flask import Blueprint, abort, current_app, jsonify, redirect, request
from prometheus_client import Counter

log = logging.getLogger(__name__)
bp = Blueprint("shortener", __name__)

# Business metrics, exposed on /metrics next to the HTTP metrics of prometheus-flask-exporter.
REDIRECTS = Counter("url_shortener_redirects_total", "Number of successful short-link redirects.")
LINKS_CREATED = Counter("url_shortener_links_created_total", "Number of short links created.")

MAX_URL_LENGTH = 2048


def _store():
    return current_app.extensions["store"]


def _is_valid_url(value) -> bool:
    if not isinstance(value, str) or len(value) > MAX_URL_LENGTH:
        return False
    parts = urlsplit(value)
    return parts.scheme in ("http", "https") and bool(parts.netloc)


@bp.post("/links")
def create_link():
    payload = request.get_json(silent=True)
    url = payload.get("url") if isinstance(payload, dict) else None
    if not _is_valid_url(url):
        abort(400, "Request body must be JSON with an http(s) 'url' field.")

    code = _store().create_link(url)
    LINKS_CREATED.inc()
    log.info("link created", extra={"code": code})
    return jsonify(code=code, url=url, short_url=request.host_url + code), 201


@bp.get("/<code>")
def follow_link(code):
    url = _store().resolve_and_count(code)
    if url is None:
        abort(404, "Unknown short code.")
    REDIRECTS.inc()
    # 302 instead of 301: browsers must not cache the redirect, otherwise clicks are not counted.
    return redirect(url, code=302)


@bp.get("/links/<code>/stats")
def link_stats(code):
    link = _store().get_link(code)
    if link is None:
        abort(404, "Unknown short code.")
    return jsonify(link)


@bp.get("/health")
def health():
    """Readiness: the pod can serve traffic only if the database is reachable."""
    if _store().ping():
        return jsonify(status="ok", database="ok")
    return jsonify(status="unavailable", database="unreachable"), 503


@bp.get("/health/live")
def liveness():
    """Liveness: the process is up. Deliberately ignores the database, so a database outage
    does not make Kubernetes restart every app pod (a restart would not fix the database)."""
    return jsonify(status="ok")


@bp.get("/slow")
def slow():
    """Demo endpoint with random latency, to make the latency panels interesting."""
    delay = random.uniform(0.1, 2.0)
    time.sleep(delay)
    return jsonify(delay_seconds=round(delay, 3))


@bp.get("/error")
def error():
    """Demo endpoint that always fails, used to trigger the error-rate alert."""
    log.error("simulated failure requested")
    abort(500, "Simulated failure for alert testing.")
