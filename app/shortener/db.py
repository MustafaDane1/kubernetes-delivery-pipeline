"""PostgreSQL storage for short links."""

import logging
import os
import secrets
import string

import psycopg
from psycopg.conninfo import make_conninfo
from psycopg_pool import ConnectionPool

log = logging.getLogger(__name__)

CODE_ALPHABET = string.ascii_letters + string.digits
CODE_LENGTH = 7

SCHEMA = """
CREATE TABLE IF NOT EXISTS links (
    code       VARCHAR(16) PRIMARY KEY,
    url        TEXT        NOT NULL,
    clicks     BIGINT      NOT NULL DEFAULT 0,
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
)
"""

# Several pods start at the same time and all try to create the table. A transaction-level
# advisory lock makes them take turns, avoiding a race inside CREATE TABLE IF NOT EXISTS.
SCHEMA_LOCK_ID = 7_201_001

# How long to wait for the database at startup (e.g. Postgres container still booting).
STARTUP_WAIT_SECONDS = 30


def _required_env(name: str) -> str:
    value = os.environ.get(name)
    if not value:
        raise RuntimeError(f"Missing required environment variable: {name}")
    return value


class PostgresStore:
    def __init__(self, conninfo: str):
        self.pool = ConnectionPool(
            conninfo,
            min_size=1,
            max_size=10,
            timeout=5,
            # Validate connections on checkout so the app recovers after a Postgres restart.
            check=ConnectionPool.check_connection,
            open=True,
        )

    @classmethod
    def from_env(cls) -> "PostgresStore":
        conninfo = make_conninfo(
            host=_required_env("DB_HOST"),
            port=os.environ.get("DB_PORT", "5432"),
            dbname=_required_env("DB_NAME"),
            user=_required_env("DB_USER"),
            password=_required_env("DB_PASSWORD"),
            connect_timeout=3,
        )
        return cls(conninfo)

    def init_schema(self) -> None:
        self.pool.wait(timeout=STARTUP_WAIT_SECONDS)
        with self.pool.connection() as conn:
            conn.execute("SELECT pg_advisory_xact_lock(%s)", (SCHEMA_LOCK_ID,))
            conn.execute(SCHEMA)
        log.info("database schema ready")

    def create_link(self, url: str) -> str:
        with self.pool.connection() as conn:
            # 62^7 possible codes, so a collision is very unlikely, but handle it anyway.
            for _ in range(5):
                code = "".join(secrets.choice(CODE_ALPHABET) for _ in range(CODE_LENGTH))
                row = conn.execute(
                    "INSERT INTO links (code, url) VALUES (%s, %s) "
                    "ON CONFLICT (code) DO NOTHING RETURNING code",
                    (code, url),
                ).fetchone()
                if row:
                    return code
        raise RuntimeError("Could not generate a unique short code")

    def resolve_and_count(self, code: str) -> str | None:
        """Return the target URL and increment its click count in one atomic statement."""
        with self.pool.connection() as conn:
            row = conn.execute(
                "UPDATE links SET clicks = clicks + 1 WHERE code = %s RETURNING url", (code,)
            ).fetchone()
        return row[0] if row else None

    def get_link(self, code: str) -> dict | None:
        with self.pool.connection() as conn:
            row = conn.execute(
                "SELECT code, url, clicks, created_at FROM links WHERE code = %s", (code,)
            ).fetchone()
        if row is None:
            return None
        return {
            "code": row[0],
            "url": row[1],
            "clicks": row[2],
            "created_at": row[3].isoformat(),
        }

    def ping(self) -> bool:
        try:
            with self.pool.connection(timeout=2) as conn:
                conn.execute("SELECT 1")
            return True
        except psycopg.Error as exc:
            log.warning("database health check failed", extra={"error": str(exc)})
            return False
