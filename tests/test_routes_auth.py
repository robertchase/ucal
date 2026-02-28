"""Tests for ucal.api.routes_auth."""

from unittest.mock import MagicMock, patch

from fastapi.testclient import TestClient


class TestLogin:
    """Tests for GET /auth/login."""

    def test_redirects_to_google(self, client: TestClient) -> None:
        """Redirects to Google OAuth consent screen."""
        with patch(
            "ucal.api.routes_auth.auth.build_auth_url",
            return_value="https://accounts.google.com/o/oauth2/auth?foo=bar",
        ):
            resp = client.get("/auth/login", follow_redirects=False)
            assert resp.status_code == 307
            assert "accounts.google.com" in resp.headers["location"]


class TestCallback:
    """Tests for GET /auth/callback."""

    def test_exchanges_code_and_redirects(self, client: TestClient) -> None:
        """Exchanges auth code for tokens and redirects to /."""
        with patch("ucal.api.routes_auth.auth.exchange_code") as mock_exchange:
            resp = client.get("/auth/callback?code=test-code", follow_redirects=False)
            assert resp.status_code == 307
            assert resp.headers["location"] == "/"
            mock_exchange.assert_called_once_with("test-code")

    def test_returns_400_on_error(self, client: TestClient) -> None:
        """Returns 400 when Google sends an error parameter."""
        resp = client.get("/auth/callback?error=access_denied")
        assert resp.status_code == 400

    def test_returns_400_when_no_code(self, client: TestClient) -> None:
        """Returns 400 when no code parameter is provided."""
        resp = client.get("/auth/callback")
        assert resp.status_code == 400


class TestAuthStatus:
    """Tests for GET /auth/status."""

    def test_authenticated_true(self, client: TestClient) -> None:
        """Returns authenticated=true when credentials exist."""
        with patch(
            "ucal.api.routes_auth.auth.get_credentials",
            return_value=MagicMock(),
        ):
            resp = client.get("/auth/status")
            assert resp.json() == {"authenticated": True}

    def test_authenticated_false(self, client: TestClient) -> None:
        """Returns authenticated=false when no credentials."""
        with patch(
            "ucal.api.routes_auth.auth.get_credentials",
            return_value=None,
        ):
            resp = client.get("/auth/status")
            assert resp.json() == {"authenticated": False}
