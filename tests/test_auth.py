"""Tests for ucal.logic.auth."""

import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from ucal.logic import auth


@pytest.fixture()
def token_data() -> dict:
    """Valid token data for testing."""
    return {
        "token": "access-token-123",
        "refresh_token": "refresh-token-456",
        "token_uri": "https://oauth2.googleapis.com/token",
        "client_id": "client-id",
        "client_secret": "client-secret",
        "scopes": ["https://www.googleapis.com/auth/calendar.readonly"],
        "expiry": "2099-12-31T23:59:59",
    }


@pytest.fixture()
def token_file(tmp_path: Path, token_data: dict) -> Path:
    """Write a token file and patch config to point at it."""
    token_path = tmp_path / "token.json"
    token_path.write_text(json.dumps(token_data))
    return token_path


class TestGetCredentials:
    """Tests for get_credentials()."""

    def test_returns_none_when_no_file(self, tmp_path: Path) -> None:
        """Returns None when the token file doesn't exist."""
        with patch.object(auth.CONFIG, "token_path", str(tmp_path / "missing.json")):
            assert auth.get_credentials() is None

    def test_returns_none_for_invalid_json(self, tmp_path: Path) -> None:
        """Returns None when the token file contains invalid JSON."""
        bad_file = tmp_path / "bad.json"
        bad_file.write_text("not json")
        with patch.object(auth.CONFIG, "token_path", str(bad_file)):
            assert auth.get_credentials() is None

    def test_returns_valid_credentials(self, token_file: Path) -> None:
        """Returns Credentials when the token is valid."""
        with patch.object(auth.CONFIG, "token_path", str(token_file)):
            mock_creds = MagicMock()
            mock_creds.valid = True
            with patch(
                "ucal.logic.auth.Credentials.from_authorized_user_file",
                return_value=mock_creds,
            ):
                result = auth.get_credentials()
                assert result is mock_creds

    def test_refreshes_expired_token(self, token_file: Path) -> None:
        """Refreshes and returns credentials when token is expired."""
        mock_creds = MagicMock()
        mock_creds.valid = False
        mock_creds.expired = True
        mock_creds.refresh_token = "refresh-token"
        mock_creds.token = "new-token"
        mock_creds.token_uri = "https://oauth2.googleapis.com/token"
        mock_creds.client_id = "client-id"
        mock_creds.client_secret = "client-secret"
        mock_creds.scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
        mock_creds.expiry = None

        with (
            patch.object(auth.CONFIG, "token_path", str(token_file)),
            patch(
                "ucal.logic.auth.Credentials.from_authorized_user_file",
                return_value=mock_creds,
            ),
        ):
            result = auth.get_credentials()
            mock_creds.refresh.assert_called_once()
            assert result is mock_creds

    def test_returns_none_when_refresh_fails(self, token_file: Path) -> None:
        """Returns None when token refresh raises an exception."""
        mock_creds = MagicMock()
        mock_creds.valid = False
        mock_creds.expired = True
        mock_creds.refresh_token = "refresh-token"
        mock_creds.refresh.side_effect = Exception("refresh failed")

        with (
            patch.object(auth.CONFIG, "token_path", str(token_file)),
            patch(
                "ucal.logic.auth.Credentials.from_authorized_user_file",
                return_value=mock_creds,
            ),
        ):
            assert auth.get_credentials() is None


class TestBuildAuthUrl:
    """Tests for build_auth_url()."""

    def test_returns_google_url(self) -> None:
        """Returns a URL pointing to Google's OAuth server."""
        mock_flow = MagicMock()
        mock_flow.authorization_url.return_value = (
            "https://accounts.google.com/o/oauth2/auth?foo=bar",
            "state",
        )
        mock_flow.code_verifier = "test-verifier"
        with patch("ucal.logic.auth._load_flow", return_value=mock_flow):
            url = auth.build_auth_url()
            assert "accounts.google.com" in url

    def test_stores_code_verifier(self) -> None:
        """Stores the PKCE code verifier in module state."""
        mock_flow = MagicMock()
        mock_flow.authorization_url.return_value = ("https://example.com", "state")
        mock_flow.code_verifier = "pkce-verifier-123"
        with patch("ucal.logic.auth._load_flow", return_value=mock_flow):
            auth.build_auth_url()
            assert auth._pending_code_verifier == "pkce-verifier-123"

    def test_passes_state(self) -> None:
        """Passes the state parameter through to authorization_url."""
        mock_flow = MagicMock()
        mock_flow.authorization_url.return_value = ("https://example.com", "state")
        mock_flow.code_verifier = "test-verifier"
        with patch("ucal.logic.auth._load_flow", return_value=mock_flow):
            auth.build_auth_url(state="my-state")
            call_kwargs = mock_flow.authorization_url.call_args[1]
            assert call_kwargs["state"] == "my-state"


class TestExchangeCode:
    """Tests for exchange_code()."""

    def test_exchanges_code_and_saves(self, tmp_path: Path) -> None:
        """Exchanges auth code for credentials and persists them."""
        mock_creds = MagicMock()
        mock_creds.token = "new-access-token"
        mock_creds.refresh_token = "new-refresh-token"
        mock_creds.token_uri = "https://oauth2.googleapis.com/token"
        mock_creds.client_id = "cid"
        mock_creds.client_secret = "csecret"
        mock_creds.scopes = ["https://www.googleapis.com/auth/calendar.readonly"]
        mock_creds.expiry = None

        mock_flow = MagicMock()
        mock_flow.credentials = mock_creds

        token_path = tmp_path / "token.json"

        # Simulate build_auth_url having stored a code verifier
        auth._pending_code_verifier = "test-pkce-verifier"

        with (
            patch("ucal.logic.auth._load_flow", return_value=mock_flow),
            patch.object(auth.CONFIG, "token_path", str(token_path)),
        ):
            result = auth.exchange_code("auth-code-123")
            assert mock_flow.code_verifier == "test-pkce-verifier"
            mock_flow.fetch_token.assert_called_once_with(code="auth-code-123")
            assert result is mock_creds
            assert auth._pending_code_verifier is None
            assert token_path.exists()

            saved = json.loads(token_path.read_text())
            assert saved["token"] == "new-access-token"
            assert saved["refresh_token"] == "new-refresh-token"


class TestSaveCredentials:
    """Tests for _save_credentials()."""

    def test_creates_parent_directories(self, tmp_path: Path) -> None:
        """Creates parent directories when they don't exist."""
        token_path = tmp_path / "deep" / "nested" / "token.json"
        mock_creds = MagicMock()
        mock_creds.token = "t"
        mock_creds.refresh_token = "r"
        mock_creds.token_uri = "https://oauth2.googleapis.com/token"
        mock_creds.client_id = "c"
        mock_creds.client_secret = "s"
        mock_creds.scopes = ["scope"]
        mock_creds.expiry = None

        with patch.object(auth.CONFIG, "token_path", str(token_path)):
            auth._save_credentials(mock_creds)
            assert token_path.exists()
