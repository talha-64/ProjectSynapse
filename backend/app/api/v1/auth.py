from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Response, status
from sqlalchemy.orm import Session

from app.core.config import Settings, get_settings
from app.core.deps import AuthIdentity, get_auth_identity
from app.core.rate_limit import rate_limit_auth
from app.db.session import get_db
from app.schemas.auth import (
    AuthTokenResponse,
    FirstLoginPasswordChangeRequest,
    LoginRequest,
    LogoutRequest,
    MeResponse,
    PasswordResetConfirmRequest,
    PasswordResetConfirmResponse,
    PasswordResetRequest,
    PasswordResetRequestResponse,
    RefreshRequest,
    RegisterRequest,
    UserProfileResponse,
)
from app.services.auth_service import AuthError, AuthService
from app.services.workspace_service import WorkspaceService

router = APIRouter(prefix="/auth", tags=["auth"])


@router.post(
    "/register",
    response_model=AuthTokenResponse,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(rate_limit_auth)],
)
def register(
    payload: RegisterRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Public student-only registration (Figma 19:7)."""
    try:
        return AuthService.register(db, payload=payload, settings=settings)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/login",
    response_model=AuthTokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def login(
    payload: LoginRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Authenticate with email and password; resolves authoritative workspace roles server-side."""
    try:
        return AuthService.login(db, payload=payload, settings=settings)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/first-login-password",
    response_model=AuthTokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def first_login_password_change(
    payload: FirstLoginPasswordChangeRequest,
    identity: AuthIdentity = Depends(get_auth_identity),
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Complete forced first-login password change for provisioned staff (Figma 105:1539)."""
    try:
        return AuthService.change_first_login_password(
            db, user=identity.user, payload=payload, settings=settings
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/refresh",
    response_model=AuthTokenResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def refresh_tokens(
    payload: RefreshRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> AuthTokenResponse:
    """Rotate refresh token and issue a fresh JWT access token."""
    try:
        return AuthService.refresh(
            db,
            raw_refresh_token=payload.refresh_token,
            workspace_id=payload.workspace_id,
            settings=settings,
        )
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc


@router.post(
    "/logout",
    status_code=status.HTTP_204_NO_CONTENT,
)
def logout(
    payload: LogoutRequest,
    db: Session = Depends(get_db),
) -> Response:
    """Revoke the provided refresh token."""
    AuthService.logout(db, raw_refresh_token=payload.refresh_token)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/password-reset/request",
    response_model=PasswordResetRequestResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def request_password_reset(
    payload: PasswordResetRequest,
    db: Session = Depends(get_db),
    settings: Settings = Depends(get_settings),
) -> PasswordResetRequestResponse:
    """Initiate password recovery (uniform response prevents account enumeration)."""
    AuthService.request_password_reset(db, email=payload.email, settings=settings)
    return PasswordResetRequestResponse(
        message="If an account matches that email, the reset link will arrive shortly."
    )


@router.post(
    "/password-reset/confirm",
    response_model=PasswordResetConfirmResponse,
    dependencies=[Depends(rate_limit_auth)],
)
def confirm_password_reset(
    payload: PasswordResetConfirmRequest,
    db: Session = Depends(get_db),
) -> PasswordResetConfirmResponse:
    """Consume a single-use password reset token, update password, and revoke active sessions."""
    try:
        AuthService.confirm_password_reset(db, payload=payload)
    except AuthError as exc:
        raise HTTPException(status_code=exc.status_code, detail=str(exc)) from exc
    return PasswordResetConfirmResponse(
        message="Password has been updated. Please sign in with your new password."
    )


@router.get("/me", response_model=MeResponse)
def get_me(
    identity: AuthIdentity = Depends(get_auth_identity),
    db: Session = Depends(get_db),
) -> MeResponse:
    """Return the authenticated user's profile, authorized workspaces, and active context."""
    workspaces = WorkspaceService.list_user_workspaces(db, identity.user.id)
    active_ws = None
    if identity.claims.workspace_id:
        active_ws = next(
            (ws for ws in workspaces if ws.id == identity.claims.workspace_id),
            None,
        )
    return MeResponse(
        user=UserProfileResponse.model_validate(identity.user),
        workspaces=workspaces,
        active_workspace=active_ws,
        active_role=active_ws.role if active_ws else None,
        is_convener=active_ws.is_convener if active_ws else False,
    )
