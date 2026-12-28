from __future__ import annotations

import logging
import uuid
from datetime import datetime, timedelta, timezone

from sqlalchemy import select, update
from sqlalchemy.orm import Session

from app.core.config import Settings
from app.core.security import (
    create_access_token,
    generate_opaque_token,
    hash_password,
    hash_token,
    verify_password,
)
from app.models.auth import (
    PasswordResetToken,
    RefreshToken,
    User,
    WorkspaceMembership,
    WorkspaceRole,
)
from app.schemas.auth import (
    AuthTokenResponse,
    LoginRequest,
    PasswordResetConfirmRequest,
    RegisterRequest,
    UserProfileResponse,
)
from app.services.workspace_service import WorkspaceService

logger = logging.getLogger(__name__)


class AuthError(ValueError):
    """Raised when authentication, refresh, or password reset fails."""

    def __init__(self, message: str, status_code: int = 401) -> None:
        super().__init__(message)
        self.status_code = status_code


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


def _as_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


class AuthService:
    """Handles user registration, login, rotating refresh tokens, logout, and password reset."""

    @staticmethod
    def _issue_session_tokens(
        db: Session,
        *,
        user: User,
        settings: Settings,
        preferred_workspace_id: str | None = None,
        token_family_id: str | None = None,
    ) -> tuple[AuthTokenResponse, RefreshToken]:
        workspaces = WorkspaceService.list_user_workspaces(db, user.id)
        active_ws = None
        if preferred_workspace_id:
            active_ws = next(
                (ws for ws in workspaces if ws.id == preferred_workspace_id), None
            )
        if active_ws is None and len(workspaces) == 1:
            active_ws = workspaces[0]

        access_token = create_access_token(
            user_id=user.id,
            email=user.email,
            workspace_id=active_ws.id if active_ws else None,
            workspace_slug=active_ws.slug if active_ws else None,
            role=active_ws.role if active_ws else None,
            settings=settings,
        )

        raw_refresh = generate_opaque_token()
        refresh_row = RefreshToken(
            user_id=user.id,
            workspace_id=active_ws.id if active_ws else None,
            token_hash=hash_token(raw_refresh),
            token_family_id=token_family_id or str(uuid.uuid4()),
            expires_at=_utcnow() + timedelta(days=settings.REFRESH_TOKEN_EXPIRE_DAYS),
        )
        db.add(refresh_row)
        db.flush()

        response = AuthTokenResponse(
            access_token=access_token,
            refresh_token=raw_refresh,
            expires_in=settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60,
            user=UserProfileResponse.model_validate(user),
            workspaces=workspaces,
            active_workspace=active_ws,
            active_role=active_ws.role if active_ws else None,
        )
        return response, refresh_row

    @classmethod
    def register(
        cls,
        db: Session,
        *,
        payload: RegisterRequest,
        settings: Settings,
    ) -> AuthTokenResponse:
        normalized_email = payload.email.strip().lower()
        existing = db.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()
        if existing is not None:
            raise AuthError(
                "An account with this email address already exists.",
                status_code=409,
            )

        user = User(
            email=normalized_email,
            full_name=payload.full_name.strip(),
            registration_id=(
                payload.registration_id.strip() if payload.registration_id else None
            ),
            password_hash=hash_password(payload.password),
            is_active=True,
        )
        db.add(user)
        db.flush()

        default_ws = WorkspaceService.ensure_default_workspace(db, settings)
        membership = WorkspaceMembership(
            user_id=user.id,
            workspace_id=default_ws.id,
            role=WorkspaceRole(payload.role),
        )
        db.add(membership)
        db.flush()

        response, _ = cls._issue_session_tokens(
            db,
            user=user,
            settings=settings,
            preferred_workspace_id=default_ws.id,
        )
        db.commit()
        return response

    @classmethod
    def login(
        cls,
        db: Session,
        *,
        payload: LoginRequest,
        settings: Settings,
    ) -> AuthTokenResponse:
        normalized_email = payload.email.strip().lower()
        user = db.execute(
            select(User).where(User.email == normalized_email)
        ).scalar_one_or_none()

        if user is None or not user.is_active or not verify_password(
            payload.password, user.password_hash
        ):
            raise AuthError("Invalid email or password.", status_code=401)

        response, _ = cls._issue_session_tokens(db, user=user, settings=settings)
        db.commit()
        return response

    @classmethod
    def refresh(
        cls,
        db: Session,
        *,
        raw_refresh_token: str,
        workspace_id: str | None,
        settings: Settings,
    ) -> AuthTokenResponse:
        token_hash = hash_token(raw_refresh_token)
        stored = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()

        if stored is None:
            raise AuthError("Invalid refresh token.", status_code=401)

        now = _utcnow()
        # Reuse detection: if an already-revoked token is replayed, revoke the entire family.
        if stored.revoked_at is not None:
            db.execute(
                update(RefreshToken)
                .where(
                    RefreshToken.token_family_id == stored.token_family_id,
                    RefreshToken.revoked_at.is_(None),
                )
                .values(revoked_at=now)
            )
            db.commit()
            raise AuthError(
                "Refresh token reuse detected. Session has been revoked.",
                status_code=401,
            )

        if _as_utc(stored.expires_at) <= now:
            stored.revoked_at = now
            db.commit()
            raise AuthError("Refresh token has expired.", status_code=401)

        user = db.execute(
            select(User).where(User.id == stored.user_id)
        ).scalar_one_or_none()
        if user is None or not user.is_active:
            raise AuthError("Account is inactive.", status_code=401)

        target_ws_id = workspace_id or stored.workspace_id
        response, new_row = cls._issue_session_tokens(
            db,
            user=user,
            settings=settings,
            preferred_workspace_id=target_ws_id,
            token_family_id=stored.token_family_id,
        )
        stored.revoked_at = now
        stored.replaced_by_id = new_row.id
        db.commit()
        return response

    @classmethod
    def logout(cls, db: Session, *, raw_refresh_token: str) -> None:
        token_hash = hash_token(raw_refresh_token)
        stored = db.execute(
            select(RefreshToken).where(RefreshToken.token_hash == token_hash)
        ).scalar_one_or_none()
        if stored is not None and stored.revoked_at is None:
            stored.revoked_at = _utcnow()
            db.commit()

    @classmethod
    def request_password_reset(
        cls,
        db: Session,
        *,
        email: str,
        settings: Settings,
    ) -> str | None:
        """Create a single-use password reset token if email exists; return raw token."""
        normalized_email = email.strip().lower()
        user = db.execute(
            select(User).where(User.email == normalized_email, User.is_active.is_(True))
        ).scalar_one_or_none()
        if user is None:
            return None

        now = _utcnow()
        # Invalidate any prior unused reset tokens for this user.
        db.execute(
            update(PasswordResetToken)
            .where(
                PasswordResetToken.user_id == user.id,
                PasswordResetToken.used_at.is_(None),
            )
            .values(used_at=now)
        )

        raw_token = generate_opaque_token()
        reset_row = PasswordResetToken(
            user_id=user.id,
            token_hash=hash_token(raw_token),
            expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
        )
        db.add(reset_row)
        db.commit()

        if settings.APP_ENV == "development":
            logger.info(
                "DEV password reset token for %s: #/reset-password?token=%s",
                user.email,
                raw_token,
            )
        return raw_token

    @classmethod
    def confirm_password_reset(
        cls,
        db: Session,
        *,
        payload: PasswordResetConfirmRequest,
    ) -> None:
        token_hash = hash_token(payload.token)
        reset_row = db.execute(
            select(PasswordResetToken).where(
                PasswordResetToken.token_hash == token_hash
            )
        ).scalar_one_or_none()

        now = _utcnow()
        if (
            reset_row is None
            or reset_row.used_at is not None
            or _as_utc(reset_row.expires_at) <= now
        ):
            raise AuthError("Invalid or expired password reset token.", status_code=400)

        user = db.execute(
            select(User).where(User.id == reset_row.user_id)
        ).scalar_one_or_none()
        if user is None or not user.is_active:
            raise AuthError("Invalid or expired password reset token.", status_code=400)

        user.password_hash = hash_password(payload.new_password)
        reset_row.used_at = now
        # Revoke all active refresh sessions after password reset.
        db.execute(
            update(RefreshToken)
            .where(
                RefreshToken.user_id == user.id,
                RefreshToken.revoked_at.is_(None),
            )
            .values(revoked_at=now)
        )
        db.commit()
