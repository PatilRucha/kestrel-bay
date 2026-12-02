"""Shared test setup: one app client, with a throwaway "handled" database."""
# Used by: pytest, automatically, for every test that asks for `client`.
import pytest
from fastapi.testclient import TestClient


@pytest.fixture(scope="session")
def client(tmp_path_factory):
    # Use a throwaway database so the tests never touch the real handled.db.
    db = tmp_path_factory.mktemp("db") / "handled.db"
    from app import handled
    handled.DB = db   # handled.py reads HANDLED_DB once at import; another test file may have imported it first
    from app.main import app
    handled.init()
    return TestClient(app)
