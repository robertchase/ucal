"""Authentication routes: OAuth2 login and callback."""

from meander import HTTPException, Response

from ucal.logic import auth


def login():
    """Redirect to Google OAuth2 consent screen."""
    url = auth.build_auth_url()
    return Response(code=302, message="Found", headers={"Location": url})


def callback(code: str = None, error: str = None, **kwargs):
    """Handle Google OAuth2 callback.

    Exchanges the authorization code for tokens, stores them,
    and redirects to the main page.
    """
    if error:
        raise HTTPException(400, "Bad Request", f"OAuth error: {error}")
    if not code:
        raise HTTPException(400, "Bad Request", "Missing authorization code")

    auth.exchange_code(code)
    return Response(code=302, message="Found", headers={"Location": "/"})


def auth_status():
    """Check whether valid credentials exist.

    Returns:
        ``{"authenticated": true}`` or ``{"authenticated": false}``.
    """
    creds = auth.get_credentials()
    return {"authenticated": creds is not None}
