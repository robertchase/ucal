"""Tests for ucal.api.routes_auth."""

from unittest.mock import MagicMock, patch

import pytest
from meander import HTTPException, Response

from ucal.api.routes_auth import auth_status, callback, login


class TestLogin:
    """Tests for login handler."""

    def test_redirects_to_google(self) -> None:
        """Returns a 302 redirect to Google OAuth consent screen."""
        with patch(
            "ucal.api.routes_auth.auth.build_auth_url",
            return_value="https://accounts.google.com/o/oauth2/auth?foo=bar",
        ):
            result = login()
            assert isinstance(result, Response)
            assert result.code == 302
            assert "accounts.google.com" in result.headers["Location"]


class TestCallback:
    """Tests for callback handler."""

    def test_exchanges_code_and_redirects(self) -> None:
        """Exchanges auth code for tokens and redirects to /."""
        with patch("ucal.api.routes_auth.auth.exchange_code") as mock_exchange:
            result = callback(code="test-code")
            assert isinstance(result, Response)
            assert result.code == 302
            assert result.headers["Location"] == "/"
            mock_exchange.assert_called_once_with("test-code")

    def test_raises_400_on_error(self) -> None:
        """Raises HTTPException when Google sends an error parameter."""
        with pytest.raises(HTTPException) as exc_info:
            callback(error="access_denied")
        assert exc_info.value.code == 400

    def test_raises_400_when_no_code(self) -> None:
        """Raises HTTPException when no code parameter is provided."""
        with pytest.raises(HTTPException) as exc_info:
            callback()
        assert exc_info.value.code == 400


class TestAuthStatus:
    """Tests for auth_status handler."""

    def test_authenticated_true(self) -> None:
        """Returns authenticated=true when credentials exist."""
        with patch(
            "ucal.api.routes_auth.auth.get_credentials",
            return_value=MagicMock(),
        ):
            result = auth_status()
            assert result == {"authenticated": True}

    def test_authenticated_false(self) -> None:
        """Returns authenticated=false when no credentials."""
        with patch(
            "ucal.api.routes_auth.auth.get_credentials",
            return_value=None,
        ):
            result = auth_status()
            assert result == {"authenticated": False}
