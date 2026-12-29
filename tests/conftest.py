"""Test setup. Runs before any test.

The environment variables are set BEFORE the app is imported, so the tests
never use your real API key and never contact Gemini.
"""
import os

os.environ["GEMINI_API_KEY"] = "test-key"
os.environ["GEMINI_MODELS"] = "model-a,model-b,model-c"

import pytest
from fastapi.testclient import TestClient

from app.main import app
from app.services import gemini_service


class _BlockedClient:
    """Safety net: any test that forgets to fake Gemini fails instead of calling it."""

    def __getattr__(self, name):
        raise AssertionError("A test tried to call the real Gemini API.")


@pytest.fixture(autouse=True)
def block_real_gemini(monkeypatch):
    monkeypatch.setattr(gemini_service, "client", _BlockedClient())


@pytest.fixture
def client():
    return TestClient(app)