"""Safe, transactional cleanup script for removing seeded/dummy demo data.

Removes ONLY seeded/dummy staff, students, teams, and archive proposals while
preserving real uploaded proposals, real student teams, and active accounts.

Usage (from `backend/`):
    # Dry-run preview (default — makes NO database changes):
    .\.venv\Scripts\python.exe scripts\cleanup_demo_data.py

    # Execute cleanup inside a single transaction:
    .\.venv\Scripts\python.exe scripts\cleanup_demo_data.py --apply
"""

from __future__ import annotations

import argparse
import sys
from dataclasses import dataclass
from pathlib import Path

# Ensure `backend/` is on sys.path when invoked as a script.
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.orm import Session

from app.db.session import SessionLocal
from app.models.audit import AuditEvent
from app.models.auth import (
    PasswordResetToken,
    RefreshToken,
    User,
    WorkspaceMembership,
)
from app.models.proposal import Proposal, ProposalDNARecord
from app.models.similarity import (
    CalibrationConfig,
    ProposalEmbedding,
    SimilarityMatch,
    SimilarityRun,
)
from app.models.team import Team, TeamMember

DUMMY_STAFF_EMAILS: frozenset[str] = frozenset(
    {
        "hira.nadeem@example.edu",
        "sana.mir@example.edu",
    }
)

DUMMY_STUDENT_EMAILS: frozenset[str] = frozenset(
    {
        "talha@example.edu",
        "ahmad@example.edu",
        "yousaf@example.edu",
        "sara@example.edu",
        "bilal@example.edu",
        "hamza@example.edu",
        "ayesha.noor@example.edu",
    }
)

DUMMY_USER_EMAILS: frozenset[str] = DUMMY_STAFF_EMAILS | DUMMY_STUDENT_EMAILS

DUMMY_TEAM_JOIN_CODES: frozenset[str] = frozenset(
    {
        "SYNA-2026",
        "CLIN-2026",
        "ACCE-2026",
    }
)

SEEDED_PROPOSAL_PREFIXES: tuple[str, ...] = (
    "FYP-2024-089",
    "FYP-2024-071",
    "FYP-2025-033",
    "FYP-2024-052",
    "FYP-2026-014",
)


@dataclass
class CleanupPlan:
    dummy_users: list[tuple[str, str, str]]  # (id, email, full_name)
    dummy_teams: list[tuple[str, str, str]]  # (id, team_name, join_code)
    dummy_proposals: list[tuple[str, str, str]]  # (id, filename, storage_key)
    teams_to_clear_supervisor: list[tuple[str, str]]  # (id, team_name)
    counts: dict[str, int]
    dummy_user_ids: list[str]
    dummy_team_ids: list[str]
    dummy_proposal_ids: list[str]
    dummy_match_ids: list[str]


def build_cleanup_plan(db: Session) -> CleanupPlan:
    """Compute the exact set of dummy/seeded records to delete or unlink."""
    user_rows = db.execute(
        select(User.id, User.email, User.full_name)
        .where(func.lower(User.email).in_(DUMMY_USER_EMAILS))
        .order_by(User.email)
    ).all()
    dummy_users = [(r[0], r[1], r[2]) for r in user_rows]
    dummy_user_ids = [r[0] for r in dummy_users]

    team_filters = [Team.join_code.in_(DUMMY_TEAM_JOIN_CODES)]
    if dummy_user_ids:
        team_filters.append(Team.lead_user_id.in_(dummy_user_ids))
    team_rows = db.execute(
        select(Team.id, Team.team_name, Team.join_code)
        .where(or_(*team_filters))
        .order_by(Team.team_name)
    ).all()
    dummy_teams = [(r[0], r[1], r[2]) for r in team_rows]
    dummy_team_ids = [r[0] for r in dummy_teams]

    # Remaining real teams whose supervisor_user_id points to a removed supervisor
    teams_to_clear_supervisor: list[tuple[str, str]] = []
    if dummy_user_ids:
        sup_stmt = select(Team.id, Team.team_name).where(
            Team.supervisor_user_id.in_(dummy_user_ids)
        )
        if dummy_team_ids:
            sup_stmt = sup_stmt.where(Team.id.notin_(dummy_team_ids))
        teams_to_clear_supervisor = [
            (r[0], r[1]) for r in db.execute(sup_stmt).all()
        ]

    # Seeded/demo proposals
    seeded_dna_prop_ids = list(
        db.execute(
            select(ProposalDNARecord.proposal_id).where(
                ProposalDNARecord.extractor_provider == "seed"
            )
        ).scalars()
    )
    prop_filters = [
        Proposal.storage_key.like("%/proposals/seeded/%"),
        *(Proposal.original_filename.like(f"{p}%") for p in SEEDED_PROPOSAL_PREFIXES),
    ]
    if seeded_dna_prop_ids:
        prop_filters.append(Proposal.id.in_(seeded_dna_prop_ids))
    if dummy_user_ids:
        prop_filters.append(Proposal.uploaded_by.in_(dummy_user_ids))
    if dummy_team_ids:
        prop_filters.append(Proposal.team_id.in_(dummy_team_ids))

    prop_rows = db.execute(
        select(Proposal.id, Proposal.original_filename, Proposal.storage_key)
        .where(or_(*prop_filters))
        .order_by(Proposal.original_filename)
    ).all()
    dummy_proposals = [(r[0], r[1], r[2]) for r in prop_rows]
    dummy_proposal_ids = [r[0] for r in dummy_proposals]

    # Dependent similarity_matches
    dummy_match_ids: list[str] = []
    if dummy_proposal_ids:
        dummy_match_ids = list(
            db.execute(
                select(SimilarityMatch.id).where(
                    or_(
                        SimilarityMatch.source_proposal_id.in_(dummy_proposal_ids),
                        SimilarityMatch.target_proposal_id.in_(dummy_proposal_ids),
                    )
                )
            ).scalars()
        )

    def _count(stmt) -> int:
        return int(db.execute(stmt).scalar() or 0)

    counts: dict[str, int] = {
        "similarity_matches": len(dummy_match_ids),
        "similarity_runs": (
            _count(
                select(func.count(SimilarityRun.id)).where(
                    SimilarityRun.source_proposal_id.in_(dummy_proposal_ids)
                )
            )
            if dummy_proposal_ids
            else 0
        ),
        "proposal_embeddings": (
            _count(
                select(func.count(ProposalEmbedding.id)).where(
                    ProposalEmbedding.proposal_id.in_(dummy_proposal_ids)
                )
            )
            if dummy_proposal_ids
            else 0
        ),
        "proposal_dna": (
            _count(
                select(func.count(ProposalDNARecord.id)).where(
                    ProposalDNARecord.proposal_id.in_(dummy_proposal_ids)
                )
            )
            if dummy_proposal_ids
            else 0
        ),
        "proposals": len(dummy_proposal_ids),
        "team_members": _count(
            select(func.count(TeamMember.id)).where(
                or_(
                    *(
                        ([TeamMember.team_id.in_(dummy_team_ids)] if dummy_team_ids else [])
                        + ([TeamMember.user_id.in_(dummy_user_ids)] if dummy_user_ids else [])
                        + [func.lower(TeamMember.invited_email).in_(DUMMY_USER_EMAILS)]
                    )
                )
            )
        ),
        "teams": len(dummy_team_ids),
        "refresh_tokens": (
            _count(
                select(func.count(RefreshToken.id)).where(
                    RefreshToken.user_id.in_(dummy_user_ids)
                )
            )
            if dummy_user_ids
            else 0
        ),
        "password_reset_tokens": (
            _count(
                select(func.count(PasswordResetToken.id)).where(
                    PasswordResetToken.user_id.in_(dummy_user_ids)
                )
            )
            if dummy_user_ids
            else 0
        ),
        "workspace_memberships": (
            _count(
                select(func.count(WorkspaceMembership.id)).where(
                    WorkspaceMembership.user_id.in_(dummy_user_ids)
                )
            )
            if dummy_user_ids
            else 0
        ),
        "users": len(dummy_user_ids),
    }

    audit_filters = []
    if dummy_user_ids:
        audit_filters.append(AuditEvent.actor_user_id.in_(dummy_user_ids))
    if dummy_match_ids:
        audit_filters.append(
            (AuditEvent.target_type == "similarity_match")
            & AuditEvent.target_id.in_(dummy_match_ids)
        )
    if dummy_team_ids:
        audit_filters.append(
            (AuditEvent.target_type == "team") & AuditEvent.target_id.in_(dummy_team_ids)
        )
    if dummy_proposal_ids:
        audit_filters.append(
            (AuditEvent.target_type == "proposal")
            & AuditEvent.target_id.in_(dummy_proposal_ids)
        )
    counts["audit_events"] = (
        _count(select(func.count(AuditEvent.id)).where(or_(*audit_filters)))
        if audit_filters
        else 0
    )

    return CleanupPlan(
        dummy_users=dummy_users,
        dummy_teams=dummy_teams,
        dummy_proposals=dummy_proposals,
        teams_to_clear_supervisor=teams_to_clear_supervisor,
        counts=counts,
        dummy_user_ids=dummy_user_ids,
        dummy_team_ids=dummy_team_ids,
        dummy_proposal_ids=dummy_proposal_ids,
        dummy_match_ids=dummy_match_ids,
    )


def apply_cleanup_plan(db: Session, plan: CleanupPlan) -> None:
    """Execute the cleanup plan inside a single database transaction."""
    try:
        # 1. Clean similarity matches & null decided_by_user_id on surviving matches
        if plan.dummy_match_ids:
            db.execute(
                delete(SimilarityMatch).where(
                    SimilarityMatch.id.in_(plan.dummy_match_ids)
                )
            )
        if plan.dummy_user_ids:
            db.execute(
                update(SimilarityMatch)
                .where(SimilarityMatch.decided_by_user_id.in_(plan.dummy_user_ids))
                .values(decided_by_user_id=None)
            )
            db.execute(
                update(CalibrationConfig)
                .where(CalibrationConfig.updated_by_user_id.in_(plan.dummy_user_ids))
                .values(updated_by_user_id=None)
            )

        # 2. Clean similarity runs, embeddings, DNA, and seeded proposals
        if plan.dummy_proposal_ids:
            db.execute(
                delete(SimilarityRun).where(
                    SimilarityRun.source_proposal_id.in_(plan.dummy_proposal_ids)
                )
            )
            db.execute(
                delete(ProposalEmbedding).where(
                    ProposalEmbedding.proposal_id.in_(plan.dummy_proposal_ids)
                )
            )
            db.execute(
                delete(ProposalDNARecord).where(
                    ProposalDNARecord.proposal_id.in_(plan.dummy_proposal_ids)
                )
            )
            db.execute(
                delete(Proposal).where(Proposal.id.in_(plan.dummy_proposal_ids))
            )

        # 3. Clean audit events linked to deleted entities/users
        audit_filters = []
        if plan.dummy_user_ids:
            audit_filters.append(AuditEvent.actor_user_id.in_(plan.dummy_user_ids))
        if plan.dummy_match_ids:
            audit_filters.append(
                (AuditEvent.target_type == "similarity_match")
                & AuditEvent.target_id.in_(plan.dummy_match_ids)
            )
        if plan.dummy_team_ids:
            audit_filters.append(
                (AuditEvent.target_type == "team")
                & AuditEvent.target_id.in_(plan.dummy_team_ids)
            )
        if plan.dummy_proposal_ids:
            audit_filters.append(
                (AuditEvent.target_type == "proposal")
                & AuditEvent.target_id.in_(plan.dummy_proposal_ids)
            )
        if audit_filters:
            db.execute(delete(AuditEvent).where(or_(*audit_filters)))

        # 4. Clear supervisor_user_id on surviving real teams if pointing to removed supervisor
        if plan.teams_to_clear_supervisor:
            surviving_team_ids = [t[0] for t in plan.teams_to_clear_supervisor]
            db.execute(
                update(Team)
                .where(Team.id.in_(surviving_team_ids))
                .values(supervisor_user_id=None)
            )

        # 5. Clean dummy team members and dummy teams
        tm_filters = [func.lower(TeamMember.invited_email).in_(DUMMY_USER_EMAILS)]
        if plan.dummy_team_ids:
            tm_filters.append(TeamMember.team_id.in_(plan.dummy_team_ids))
        if plan.dummy_user_ids:
            tm_filters.append(TeamMember.user_id.in_(plan.dummy_user_ids))
        db.execute(delete(TeamMember).where(or_(*tm_filters)))

        if plan.dummy_team_ids:
            db.execute(delete(Team).where(Team.id.in_(plan.dummy_team_ids)))

        # 6. Clean tokens, workspace memberships, and dummy users
        if plan.dummy_user_ids:
            db.execute(
                delete(RefreshToken).where(
                    RefreshToken.user_id.in_(plan.dummy_user_ids)
                )
            )
            db.execute(
                delete(PasswordResetToken).where(
                    PasswordResetToken.user_id.in_(plan.dummy_user_ids)
                )
            )
            db.execute(
                delete(WorkspaceMembership).where(
                    WorkspaceMembership.user_id.in_(plan.dummy_user_ids)
                )
            )
            db.execute(delete(User).where(User.id.in_(plan.dummy_user_ids)))

        db.commit()
    except Exception:
        db.rollback()
        raise


def get_remaining_counts(db: Session) -> dict[str, int]:
    tables = [
        ("users", User.id),
        ("workspace_memberships", WorkspaceMembership.id),
        ("teams", Team.id),
        ("team_members", TeamMember.id),
        ("proposals", Proposal.id),
        ("proposal_dna", ProposalDNARecord.id),
        ("proposal_embeddings", ProposalEmbedding.id),
        ("similarity_runs", SimilarityRun.id),
        ("similarity_matches", SimilarityMatch.id),
        ("audit_events", AuditEvent.id),
    ]
    return {
        name: int(db.execute(select(func.count(col))).scalar() or 0)
        for name, col in tables
    }


def _print_plan(plan: CleanupPlan, *, applied: bool) -> None:
    mode = "APPLIED" if applied else "DRY-RUN PREVIEW (no changes committed)"
    print(f"=== ProjectSynapse Demo Data Cleanup: {mode} ===")
    print("\nRows to delete:")
    for table_name, cnt in plan.counts.items():
        print(f"  {table_name:24s}: {cnt}")

    print(f"\nDummy users targeted ({len(plan.dummy_users)}):")
    for _, email, name in plan.dummy_users:
        print(f"  - {email} ({name})")

    print(f"\nDummy teams targeted ({len(plan.dummy_teams)}):")
    for _, team_name, join_code in plan.dummy_teams:
        print(f"  - {team_name} [{join_code}]")

    if plan.teams_to_clear_supervisor:
        sup_count = len(plan.teams_to_clear_supervisor)
        print(f"\nSurviving teams with supervisor_user_id cleared ({sup_count}):")
        for _, team_name in plan.teams_to_clear_supervisor:
            print(f"  - {team_name}")

    print(f"\nSeeded/dummy proposals targeted ({len(plan.dummy_proposals)}):")
    for _, filename, _ in plan.dummy_proposals:
        print(f"  - {filename}")


def _parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        description="Safely remove seeded/dummy ProjectSynapse demo data."
    )
    parser.add_argument(
        "--apply",
        action="store_true",
        default=False,
        help="Commit deletions inside a single transaction (default is dry-run preview).",
    )
    return parser.parse_args(argv)


def main(argv: list[str] | None = None) -> None:
    args = _parse_args(argv)
    with SessionLocal() as db:
        plan = build_cleanup_plan(db)
        _print_plan(plan, applied=args.apply)
        if args.apply:
            apply_cleanup_plan(db, plan)
            remaining = get_remaining_counts(db)
            print("\n=== Remaining Table Counts (post-commit) ===")
            for table_name, cnt in remaining.items():
                print(f"  {table_name:24s}: {cnt}")
        else:
            print("\nRun again with `--apply` to execute inside a transaction.")


if __name__ == "__main__":
    main()
