"""Central configuration for ucal.

All environment variables and defaults are defined here.
Import as: ``from ucal import config as CONFIG``
Access as: ``CONFIG.port``, ``CONFIG.credentials_path``, etc.
"""

import os

# Server
host: str = os.getenv("UCAL_HOST", "127.0.0.1")
port: int = int(os.getenv("UCAL_PORT", "8000"))

# Google OAuth
credentials_path: str = os.getenv(
    "UCAL_CREDENTIALS_PATH",
    os.path.join(os.path.expanduser("~"), ".config", "ucal", "credentials.json"),
)
token_path: str = os.getenv(
    "UCAL_TOKEN_PATH",
    os.path.join(os.path.expanduser("~"), ".config", "ucal", "token.json"),
)
scopes: list[str] = [
    "https://www.googleapis.com/auth/calendar.readonly",
]

# OAuth redirect (must match Google Cloud Console)
oauth_redirect_uri: str = os.getenv(
    "UCAL_OAUTH_REDIRECT_URI", f"http://{host}:{port}/auth/callback"
)

# Cache
cache_path: str = os.getenv(
    "UCAL_CACHE_PATH",
    os.path.join(os.path.expanduser("~"), ".cache", "ucal", "events.json"),
)
