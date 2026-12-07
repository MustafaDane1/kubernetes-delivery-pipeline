# Single stage is enough: all dependencies ship as prebuilt wheels (psycopg[binary]),
# so no compiler or build tools end up in the image that a second stage would strip.
FROM python:3.13-slim

ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1

WORKDIR /app

RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --no-create-home app

# Dependencies first: this layer is cached until requirements.txt changes.
COPY requirements.txt .
RUN pip install -r requirements.txt

COPY gunicorn.conf.py .
COPY shortener/ shortener/

# Numeric UID so Kubernetes can verify runAsNonRoot.
USER 10001

EXPOSE 8000
CMD ["gunicorn", "--config", "gunicorn.conf.py", "shortener:create_app()"]
