"""URL shortener: a small Flask JSON API used to demonstrate the delivery pipeline."""

import logging
import time

from flask import Flask, g, jsonify, request
from prometheus_flask_exporter import PrometheusMetrics
from werkzeug.exceptions import HTTPException

from .logging_setup import setup_logging
from .routes import bp

log = logging.getLogger(__name__)

# Probe and scrape traffic is frequent and uninteresting: keep it out of logs and HTTP metrics.
QUIET_PATHS = ("/health", "/metrics")


def create_app(store=None) -> Flask:
    """Application factory. Tests pass an in-memory store; production uses PostgreSQL."""
    setup_logging()
    app = Flask(__name__)

    if store is None:
        from .db import PostgresStore

        store = PostgresStore.from_env()
        store.init_schema()
    app.extensions["store"] = store

    app.register_blueprint(bp)

    # Adds /metrics plus request count/latency metrics. group_by="endpoint" labels requests
    # by route name instead of raw path, so every short code does not become a new time series.
    PrometheusMetrics(app, group_by="endpoint", excluded_paths=[f"^{p}" for p in QUIET_PATHS])

    @app.before_request
    def start_timer():
        g.start_time = time.perf_counter()

    @app.after_request
    def log_request(response):
        if not request.path.startswith(QUIET_PATHS):
            log.info(
                "request",
                extra={
                    "method": request.method,
                    "path": request.path,
                    "status": response.status_code,
                    "duration_ms": round((time.perf_counter() - g.start_time) * 1000, 2),
                },
            )
        return response

    @app.errorhandler(HTTPException)
    def json_error(exc: HTTPException):
        return jsonify(error=exc.name, message=exc.description), exc.code

    return app
