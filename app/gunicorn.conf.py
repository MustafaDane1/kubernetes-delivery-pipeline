"""Gunicorn settings for running the app in a container."""

import os

bind = f"0.0.0.0:{os.environ.get('PORT', '8000')}"

# One worker process per container: we scale by adding pods, and Prometheus metrics stay
# simple (several worker processes would need prometheus_client's multiprocess mode).
# Threads give concurrency inside that single process.
workers = 1
worker_class = "gthread"
threads = int(os.environ.get("GUNICORN_THREADS", "4"))

# Must be longer than the app's startup wait for the database (30 s), or gunicorn kills
# the worker while it is still booting.
timeout = 60
graceful_timeout = 20

# Heartbeat files live in memory instead of the container filesystem (works with a
# read-only root filesystem and avoids slow disk writes).
worker_tmp_dir = "/dev/shm"

# Gunicorn's runtime control socket (gunicornc) is not needed: the container orchestrator
# manages the process. Disabling it also avoids writing to a home directory we do not have.
control_socket_disable = True

# The app logs every request itself as JSON, so gunicorn's text access log is disabled
# and gunicorn's own messages are formatted as JSON too.
accesslog = None
loglevel = os.environ.get("LOG_LEVEL", "info").lower()
logconfig_dict = {
    "version": 1,
    "disable_existing_loggers": False,
    "formatters": {"json": {"()": "shortener.logging_setup.JsonFormatter"}},
    "handlers": {
        "console": {
            "class": "logging.StreamHandler",
            "formatter": "json",
            "stream": "ext://sys.stdout",
        }
    },
    "loggers": {
        "gunicorn.error": {"handlers": ["console"], "propagate": False},
    },
}
