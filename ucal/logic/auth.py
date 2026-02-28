"""OAuth2 flow and token management for Google Calendar API."""

import json
import os
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import Flow

from ucal import config as CONFIG


def get_credentials() -> Credentials | None:
    """Load stored credentials, refreshing if expired.

    Returns ``None`` if no token file exists or the token cannot be
    refreshed.
    """
    if not os.path.exists(CONFIG.token_path):
        return None

    try:
        creds = Credentials.from_authorized_user_file(
            CONFIG.token_path, scopes=CONFIG.scopes
        )
    except (json.JSONDecodeError, ValueError, KeyError):
        return None

    if creds.valid:
        return creds

    if creds.expired and creds.refresh_token:
        try:
            creds.refresh(Request())
            _save_credentials(creds)
            return creds
        except Exception:
            return None

    return None


def build_auth_url(state: str | None = None) -> str:
    """Build the Google OAuth2 consent URL.

    Returns the authorization URL to redirect the user to.
    """
    flow = _load_flow()
    auth_url, _ = flow.authorization_url(
        access_type="offline",
        include_granted_scopes="true",
        prompt="consent",
        state=state or "",
    )
    return auth_url


def exchange_code(code: str) -> Credentials:
    """Exchange an authorization code for credentials and persist them.

    Args:
        code: The authorization code from Google's OAuth callback.

    Returns:
        The authenticated credentials.
    """
    flow = _load_flow()
    flow.fetch_token(code=code)
    creds = flow.credentials
    _save_credentials(creds)
    return creds


def _save_credentials(creds: Credentials) -> None:
    """Save credentials to the configured token path."""
    token_dir = Path(CONFIG.token_path).parent
    token_dir.mkdir(parents=True, exist_ok=True)

    data = {
        "token": creds.token,
        "refresh_token": creds.refresh_token,
        "token_uri": creds.token_uri,
        "client_id": creds.client_id,
        "client_secret": creds.client_secret,
        "scopes": list(creds.scopes) if creds.scopes else CONFIG.scopes,
    }
    if creds.expiry:
        data["expiry"] = creds.expiry.isoformat()

    with open(CONFIG.token_path, "w") as f:
        json.dump(data, f, indent=2)


def _load_flow() -> Flow:
    """Create an OAuth2 Flow from the credentials file."""
    flow = Flow.from_client_secrets_file(
        CONFIG.credentials_path,
        scopes=CONFIG.scopes,
        redirect_uri=CONFIG.oauth_redirect_uri,
    )
    return flow
