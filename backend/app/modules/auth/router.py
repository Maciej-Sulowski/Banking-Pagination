from typing import Annotated

from fastapi import APIRouter, Cookie, Depends, Request, Response, status
from limits import parse

from app.core.config import API_V1_PREFIX, Settings, SettingsDep
from app.core.db import SessionDep
from app.core.rate_limit import RateLimiterDep
from app.modules.auth.schemas import LoginRequest, TokenResponse
from app.modules.auth.service import (
    AuthService,
    InvalidCredentialsError,
    InvalidRefreshTokenError,
    IssuedTokens,
)

router = APIRouter(prefix="/auth", tags=["auth"])

REFRESH_COOKIE_NAME = "refresh_token"
# The browser sends the cookie only to the auth endpoints, never to the rest of the API.
REFRESH_COOKIE_PATH = f"{API_V1_PREFIX}{router.prefix}"


def get_auth_service(session: SessionDep, settings: SettingsDep) -> AuthService:
    return AuthService(session, settings)


AuthServiceDep = Annotated[AuthService, Depends(get_auth_service)]
RefreshCookie = Annotated[str | None, Cookie(alias=REFRESH_COOKIE_NAME)]


def token_response(response: Response, tokens: IssuedTokens, settings: Settings) -> TokenResponse:
    response.set_cookie(
        REFRESH_COOKIE_NAME,
        tokens.refresh_token,
        max_age=int(settings.refresh_token_ttl.total_seconds()),
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
    )
    # Responses carrying credentials must not be cached (RFC 6749, section 5.1).
    response.headers["Cache-Control"] = "no-store"
    return TokenResponse(
        access_token=tokens.access_token,
        expires_in=int(settings.access_token_ttl.total_seconds()),
    )


@router.post(
    "/login",
    summary="Sign in with email and password",
    responses={429: {"description": "Too many login attempts. See the Retry-After header."}},
)
async def login(
    credentials: LoginRequest,
    request: Request,
    response: Response,
    service: AuthServiceDep,
    settings: SettingsDep,
    rate_limiter: RateLimiterDep,
) -> TokenResponse:
    """Return an access token and set the refresh token cookie."""
    # Behind a reverse proxy, run uvicorn with --proxy-headers so this is the real client IP.
    client_ip = request.client.host if request.client else "unknown"
    email = credentials.email
    # Only failures count against an account, and the tight limit is per client, so an
    # attacker cannot use up the owner's allowance (see ADR 0006).
    failure_limits = [
        (parse(settings.login_rate_limit_per_email_and_ip), ("login-email-ip", email, client_ip)),
        (parse(settings.login_rate_limit_per_email), ("login-email", email)),
    ]

    # All limits are checked before the password: a blocked attempt must not reveal whether
    # it was correct. Every attempt counts per IP, because each one costs a password hash.
    await rate_limiter.hit(parse(settings.login_rate_limit_per_ip), "login-ip", client_ip)
    for limit, identifiers in failure_limits:
        await rate_limiter.check(limit, *identifiers)

    try:
        tokens = await service.login(email, credentials.password)
    except InvalidCredentialsError:
        # Concurrent attempts can overshoot a failure limit slightly before they are
        # recorded; the per-IP limit, counted up front, bounds that.
        for limit, identifiers in failure_limits:
            await rate_limiter.record(limit, *identifiers)
        raise
    return token_response(response, tokens, settings)


@router.post("/refresh", summary="Exchange the refresh token cookie for new tokens")
async def refresh(
    response: Response,
    service: AuthServiceDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> TokenResponse:
    """Rotate the refresh token. Reusing an old one signs out every session of that login."""
    if refresh_token is None:
        raise InvalidRefreshTokenError
    tokens = await service.refresh(refresh_token)
    return token_response(response, tokens, settings)


@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT, summary="Sign out")
async def logout(
    response: Response,
    service: AuthServiceDep,
    settings: SettingsDep,
    refresh_token: RefreshCookie = None,
) -> None:
    """Revoke the session and clear the cookie. Succeeds even without a session."""
    if refresh_token is not None:
        await service.logout(refresh_token)
    response.delete_cookie(
        REFRESH_COOKIE_NAME,
        path=REFRESH_COOKIE_PATH,
        httponly=True,
        secure=settings.refresh_cookie_secure,
        samesite="strict",
    )
