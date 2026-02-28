"""Shared test fixtures."""

from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

from ucal.api import create_app


@pytest.fixture()
def app():
    """Create a test FastAPI application."""
    return create_app()


@pytest.fixture()
def client(app):
    """Create a test client."""
    return TestClient(app)


@pytest.fixture()
def mock_creds():
    """Create mock Google credentials."""
    creds = MagicMock()
    creds.valid = True
    creds.expired = False
    return creds
