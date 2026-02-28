"""Authentication routes: OAuth2 login and callback."""

from fastapi import APIRouter, HTTPException
from fastapi.responses import RedirectResponse

from ucal.logic import auth

router = APIRouter(prefix="/auth", tags=["auth"])


@router.get("/login")
async def login() -> RedirectResponse:
    """Redirect to Google OAuth2 consent screen."""
    url = auth.build_auth_url()
    return RedirectResponse(url=url)


@router.get("/callback")
async def callback(
    code: str | None = None, error: str | None = None
) -> RedirectResponse:
    """Handle Google OAuth2 callback.

    Exchanges the authorization code for tokens, stores them,
    and redirects to the main page.
    """
    if error:
        raise HTTPException(status_code=400, detail=f"OAuth error: {error}")
    if not code:
        raise HTTPException(status_code=400, detail="Missing authorization code")

    auth.exchange_code(code)
    return RedirectResponse(url="/")


@router.get("/status")
async def auth_status() -> dict:
    """Check whether valid credentials exist.

    Returns:
        ``{"authenticated": true}`` or ``{"authenticated": false}``.
    """
    creds = auth.get_credentials()
    return {"authenticated": creds is not None}
