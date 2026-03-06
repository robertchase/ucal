"""Shared test fixtures."""

from unittest.mock import MagicMock

import pytest


@pytest.fixture()
def mock_creds():
    """Create mock Google credentials."""
    creds = MagicMock()
    creds.valid = True
    creds.expired = False
    return creds
