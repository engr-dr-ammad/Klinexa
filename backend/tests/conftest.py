import os
import tempfile

_tmp = tempfile.mkdtemp()
# Set KLINEXA_TEST_DATABASE_URL to run the suite against PostgreSQL (use an empty database)
os.environ["KLINEXA_DATABASE_URL"] = os.environ.get("KLINEXA_TEST_DATABASE_URL", f"sqlite:///{_tmp}/test.db")
os.environ["KLINEXA_SECRET_KEY"] = "test-secret-key-for-unit-tests-only-0123456789"
os.environ["KLINEXA_SEED_DEMO"] = "true"
os.environ["KLINEXA_LLM_PROVIDER"] = "offline"

import pytest  # noqa: E402
from fastapi.testclient import TestClient  # noqa: E402

from app.main import app  # noqa: E402
from app.seed import DEMO_PASSWORD  # noqa: E402


@pytest.fixture(scope="session")
def client():
    with TestClient(app) as c:
        yield c


def _login(client, email):
    r = client.post("/api/auth/login", data={"username": email, "password": DEMO_PASSWORD})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['access_token']}"}


@pytest.fixture(scope="session")
def admin(client):
    return _login(client, "admin@klinexa.rs")


@pytest.fixture(scope="session")
def doctor(client):
    return _login(client, "ana.jovanovic@klinexa.rs")


@pytest.fixture(scope="session")
def reception(client):
    return _login(client, "stefan.markovic@klinexa.rs")


@pytest.fixture(scope="session")
def lab(client):
    return _login(client, "nikola.stojanovic@klinexa.rs")


@pytest.fixture(scope="session")
def pharmacist(client):
    return _login(client, "ivana.djordjevic@klinexa.rs")


@pytest.fixture(scope="session")
def billing(client):
    return _login(client, "tamara.popovic@klinexa.rs")
