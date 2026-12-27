from datetime import datetime, timezone
from typing import Callable

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status

from app.core.config import Settings
from app.core.roles import Role, get_landing_route, get_role_label, get_role_permissions
from app.core.security import (
    SESSION_COOKIE_NAME,
    LoginThrottler,
    SessionManager,
    validate_request_origin,
    verify_password,
)
from app.schemas.auth import AuthMeResponse, LoginRequest, LoginResponse, UserProfile
from app.services.account_provider import AccountProvider

router = APIRouter(prefix="/api/auth", tags=["auth"])


def _build_user_profile(username: str, role: Role, display_name: str) -> UserProfile:
    return UserProfile(
        username=username,
        role=role,
        display_name=display_name,
        role_label=get_role_label(role),
        landing_route=get_landing_route(role),
        permissions=get_role_permissions(role),
    )


def get_current_user(request: Request) -> UserProfile:
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if not token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    session_manager: SessionManager = request.app.state.session_manager
    payload = session_manager.verify_token(token)
    if not payload:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired or invalid.",
        )

    username = str(payload.get("sub", ""))
    role_raw = str(payload.get("role", ""))
    try:
        role = Role(role_raw)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid session role.",
        ) from exc

    provider: AccountProvider = request.app.state.account_provider
    account = provider.get_account(username)
    display_name = account.display_name if account else get_role_label(role)
    return _build_user_profile(username=username, role=role, display_name=display_name)


def require_roles(*allowed_roles: Role) -> Callable[[UserProfile], UserProfile]:
    allowed_set = set(allowed_roles)

    def _dependency(user: UserProfile = Depends(get_current_user)) -> UserProfile:
        if user.role not in allowed_set:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="You do not have permission to access this resource.",
            )
        return user

    return _dependency


@router.post("/login", response_model=LoginResponse)
def login(body: LoginRequest, request: Request, response: Response) -> LoginResponse:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    throttler: LoginThrottler = request.app.state.throttler
    client_ip = request.client.host if request.client else "unknown"
    throttler.check_allowed(body.username, client_ip)

    provider: AccountProvider = request.app.state.account_provider
    account = provider.get_account(body.username)

    if not account or not verify_password(account.password_hash, body.password):
        throttler.record_failure(body.username, client_ip)
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid username or password.",
        )

    throttler.reset(body.username, client_ip)

    session_manager: SessionManager = request.app.state.session_manager
    token, exp_ts = session_manager.create_token(account.username, account.role)
    expires_at = datetime.fromtimestamp(exp_ts, tz=timezone.utc).isoformat()

    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=settings.AUTH_SESSION_TTL_SECONDS,
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
        path="/",
    )

    profile = _build_user_profile(
        username=account.username,
        role=account.role,
        display_name=account.display_name,
    )
    return LoginResponse(user=profile, app_env=settings.APP_ENV, expires_at=expires_at)


@router.post("/logout")
def logout(request: Request, response: Response) -> dict:
    settings: Settings = request.app.state.settings
    validate_request_origin(request, settings)

    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        session_manager: SessionManager = request.app.state.session_manager
        session_manager.revoke_token(token)

    response.delete_cookie(
        key=SESSION_COOKIE_NAME,
        path="/",
        httponly=True,
        samesite="lax",
        secure=settings.cookie_secure,
    )
    return {"status": "ok"}


@router.get("/me", response_model=AuthMeResponse)
def get_me(
    request: Request,
    current_user: UserProfile = Depends(get_current_user),
) -> AuthMeResponse:
    settings: Settings = request.app.state.settings
    return AuthMeResponse(user=current_user, app_env=settings.APP_ENV)
