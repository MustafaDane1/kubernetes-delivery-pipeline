import pytest

from shortener import create_app


class InMemoryStore:
    """Stand-in for PostgresStore so unit tests run without a database."""

    def __init__(self):
        self.links = {}
        self.healthy = True

    def create_link(self, url):
        code = f"code{len(self.links)}"
        self.links[code] = {
            "code": code,
            "url": url,
            "clicks": 0,
            "created_at": "2026-01-01T00:00:00+00:00",
        }
        return code

    def resolve_and_count(self, code):
        link = self.links.get(code)
        if link is None:
            return None
        link["clicks"] += 1
        return link["url"]

    def get_link(self, code):
        link = self.links.get(code)
        return dict(link) if link else None

    def ping(self):
        return self.healthy


@pytest.fixture(scope="session")
def app():
    # One app per test session: Prometheus metrics live in a global registry and
    # cannot be registered twice.
    return create_app(store=InMemoryStore())


@pytest.fixture
def store(app):
    fresh = InMemoryStore()
    app.extensions["store"] = fresh
    return fresh


@pytest.fixture
def client(app, store):
    return app.test_client()
