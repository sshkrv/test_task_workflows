import os
import tempfile

# Point the app at a throwaway database before any app module is imported.
_tmpdir = tempfile.mkdtemp(prefix="asset-service-test-")
os.environ["DATABASE_URL"] = f"sqlite:///{_tmpdir}/test.db"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.workflows import marketing_copy, product_image


@pytest.fixture(autouse=True)
def fast_workflows(monkeypatch):
    """Make mocked workflows near-instant and deterministic by default."""
    monkeypatch.setattr(marketing_copy, "SLEEP_RANGE", (0.0, 0.01))
    monkeypatch.setattr(product_image, "SLEEP_RANGE", (0.0, 0.01))
    monkeypatch.setattr(product_image, "FORCE_FAILURE", False)


@pytest.fixture
def client():
    # Context manager runs lifespan (schema + seed + runner loop capture).
    with TestClient(app) as c:
        yield c


@pytest.fixture
def project_id(client):
    return client.get("/api/projects").json()[0]["id"]
