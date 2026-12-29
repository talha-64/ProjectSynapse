from __future__ import annotations

import hashlib
import secrets
from datetime import datetime, timedelta, timezone
from typing import Any

import jwt
from argon2 import PasswordHasher
from argon2.exceptions import InvalidHashError, VerificationError, VerifyMismatchError
from pydantic import BaseModel

from app.core.config import Settings
from app.models.auth import WorkspaceRole

_password_hasher = PasswordHasher()


class TokenError(ValueError):
    """Raised when a JWT access token is invalid or expired."""


class TokenPayload(BaseModel):
    """Decoded claims from a verified ProjectSynapse JWT access token."""

    sub: str
    email: str
    workspace_id: str | None = None
    workspace_slug: str | None = None
    role: WorkspaceRole | None = None
    is_convener: bool = False
    exp: int
    iat: int


# Canonical 7-row RBAC permission matrix aligned with live Figma node 87:3120.
# None means denied (unchecked); string indicates allowed or scoped allowance.
RBAC_MATRIX_SPEC: list[dict[str, Any]] = [
    {
        "key": "view_proposals",
        "label": "View proposals",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: "Own team",
            WorkspaceRole.SUPERVISOR: "Assigned teams",
            WorkspaceRole.FACULTY_EVALUATOR: "Read-only archive",
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "submit_proposals",
        "label": "Submit proposals",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: "Own team (supervisor required)",
            WorkspaceRole.SUPERVISOR: None,
            WorkspaceRole.FACULTY_EVALUATOR: None,
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "evaluate_proposals",
        "label": "Evaluate proposals",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: None,
            WorkspaceRole.SUPERVISOR: None,
            WorkspaceRole.FACULTY_EVALUATOR: "allowed",
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "approve_continuation_scope",
        "label": "Approve IP handshake",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: None,
            WorkspaceRole.SUPERVISOR: "Assigned team",
            WorkspaceRole.FACULTY_EVALUATOR: None,
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "manage_roles_and_settings",
        "label": "Manage tenant policy",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: None,
            WorkspaceRole.SUPERVISOR: None,
            WorkspaceRole.FACULTY_EVALUATOR: None,
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "allocate_teams_and_edit_ids",
        "label": "Allocate teams & edit IDs",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: None,
            WorkspaceRole.SUPERVISOR: None,
            WorkspaceRole.FACULTY_EVALUATOR: "is_convener only",
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
    {
        "key": "provision_staff",
        "label": "Provision staff",
        "roles": {
            WorkspaceRole.STUDENT_SUBMITTER: None,
            WorkspaceRole.SUPERVISOR: None,
            WorkspaceRole.FACULTY_EVALUATOR: None,
            WorkspaceRole.TENANT_ADMIN: "allowed",
        },
    },
]

RBAC_SCOPE_RULES: list[str] = [
    "Student Submitter: own team only. Proposal upload unlocks after a supervisor is assigned.",
    "Supervisor: assigned teams only, including continuation handshake approvals.",
    (
        "Faculty Evaluator: governance is read-only unless is_convener is enabled "
        "for supervisor allocation and official registration ID edits."
    ),
    (
        "Tenant Admin: owns staff provisioning and tenant policy and may also "
        "allocate supervisors and manage registration IDs."
    ),
]

PERMISSION_ROLES: dict[str, set[WorkspaceRole]] = {
    row["key"]: {role for role, val in row["roles"].items() if val is not None}
    for row in RBAC_MATRIX_SPEC
}


def has_permission(
    role: WorkspaceRole, permission: str, *, is_convener: bool = False
) -> bool:
    """Return True if the canonical role (plus capability flag) holds `permission`."""
    if permission == "allocate_teams_and_edit_ids":
        return role == WorkspaceRole.TENANT_ADMIN or (
            role == WorkspaceRole.FACULTY_EVALUATOR and is_convener
        )
    allowed = PERMISSION_ROLES.get(permission, set())
    return role in allowed


def hash_password(password: str) -> str:
    """Hash a plaintext password using Argon2id."""
    return _password_hasher.hash(password)


def verify_password(password: str, password_hash: str) -> bool:
    """Verify a plaintext password against a stored Argon2id hash."""
    try:
        return _password_hasher.verify(password_hash, password)
    except (VerifyMismatchError, VerificationError, InvalidHashError):
        return False


def generate_opaque_token() -> str:
    """Generate a high-entropy URL-safe opaque token (for refresh & password reset)."""
    return secrets.token_urlsafe(48)


def generate_temporary_password() -> str:
    """Generate a strong one-time >=16-character temporary password for provisioned staff."""
    return f"Syn-{secrets.token_urlsafe(12)}"


def hash_token(raw_token: str) -> str:
    """Return deterministic SHA-256 hex digest for storing opaque tokens safely."""
    return hashlib.sha256(raw_token.encode("utf-8")).hexdigest()


def create_access_token(
    *,
    user_id: str,
    email: str,
    settings: Settings,
    workspace_id: str | None = None,
    workspace_slug: str | None = None,
    role: WorkspaceRole | None = None,
    is_convener: bool = False,
) -> str:
    """Mint a short-lived signed JWT access token."""
    now = datetime.now(timezone.utc)
    expires = now + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    payload: dict[str, Any] = {
        "sub": user_id,
        "email": email,
        "workspace_id": workspace_id,
        "workspace_slug": workspace_slug,
        "role": role.value if role else None,
        "is_convener": bool(is_convener),
        "iat": int(now.timestamp()),
        "exp": int(expires.timestamp()),
    }
    return jwt.encode(
        payload,
        settings.JWT_SECRET_KEY,
        algorithm=settings.JWT_ALGORITHM,
    )


def decode_access_token(token: str, settings: Settings) -> TokenPayload:
    """Verify signature & expiry of a JWT access token and return typed claims."""
    try:
        raw = jwt.decode(
            token,
            settings.JWT_SECRET_KEY,
            algorithms=[settings.JWT_ALGORITHM],
        )
        return TokenPayload.model_validate(raw)
    except (jwt.PyJWTError, ValueError) as exc:
        raise TokenError("Invalid or expired access token.") from exc
