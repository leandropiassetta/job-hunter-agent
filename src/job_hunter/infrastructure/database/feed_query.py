"""PostgreSQL read adapter for the automatic feed worker (ADR-0027)."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import Engine, RowMapping, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import sessionmaker

from job_hunter.application.feed import InitialMatchingCandidate, InitialMatchingCursor
from job_hunter.domain.catalog import CatalogScope


class FeedReadStoreError(RuntimeError):
    """Raised when the feed read store cannot serve a query."""


_USERS = text(
    """
    SELECT user_id
    FROM profile_users
    WHERE
        active_resume_version_id IS NOT NULL
        AND active_preference_version_id IS NOT NULL
        AND (CAST(:after_user_id AS uuid) IS NULL OR user_id > CAST(:after_user_id AS uuid))
    ORDER BY user_id
    LIMIT :limit
    """
)

_CANDIDATES = text(
    """
    SELECT opportunity.opportunity_id, opportunity.scope_key, opportunity.updated_at
    FROM catalog_opportunities AS opportunity
    WHERE
        opportunity.scope_key IN ('shared', 'user:' || CAST(:user_id AS text))
        AND EXISTS (
            SELECT 1
            FROM catalog_opportunity_postings AS membership
            JOIN catalog_source_postings AS posting
                ON posting.source_posting_id = membership.source_posting_id
                AND posting.scope_key = membership.scope_key
            WHERE
                membership.opportunity_id = opportunity.opportunity_id
                AND membership.scope_key = opportunity.scope_key
                AND posting.availability NOT IN ('closed', 'unavailable')
        )
        AND NOT EXISTS (
            SELECT 1
            FROM matching_user_job_matches AS match
            WHERE
                match.user_id = CAST(:user_id AS uuid)
                AND match.opportunity_id = opportunity.opportunity_id
                AND match.current_evaluation_id IS NOT NULL
        )
        AND NOT EXISTS (
            SELECT 1
            FROM matching_reevaluation_jobs AS job
            WHERE
                job.user_id = CAST(:user_id AS uuid)
                AND job.opportunity_id = opportunity.opportunity_id
                AND job.status IN ('pending', 'running', 'retry_scheduled')
        )
        AND (
            CAST(:after_updated_at AS timestamptz) IS NULL
            OR (opportunity.updated_at, opportunity.opportunity_id)
                < (CAST(:after_updated_at AS timestamptz), CAST(:after_opportunity_id AS uuid))
        )
    ORDER BY opportunity.updated_at DESC, opportunity.opportunity_id DESC
    LIMIT :limit
    """
)


class PostgreSQLFeedQuery:
    """Selection only; scheduling decisions stay in the application layer."""

    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(bind=engine, autoflush=False)

    def list_feed_users(self, *, after_user_id: UUID | None, limit: int) -> list[UUID]:
        rows = self._all(_USERS, {"after_user_id": after_user_id, "limit": limit})
        return [row["user_id"] for row in rows]

    def list_initial_matching_candidates(
        self,
        user_id: UUID,
        *,
        after: InitialMatchingCursor | None,
        limit: int,
    ) -> list[InitialMatchingCandidate]:
        rows = self._all(
            _CANDIDATES,
            {
                "user_id": user_id,
                "after_updated_at": after.updated_at if after is not None else None,
                "after_opportunity_id": after.opportunity_id if after is not None else None,
                "limit": limit,
            },
        )
        return [
            InitialMatchingCandidate(
                opportunity_id=row["opportunity_id"],
                opportunity_scope=_scope(row["scope_key"]),
                updated_at=row["updated_at"],
            )
            for row in rows
        ]

    def _all(self, statement: Any, parameters: dict[str, Any]) -> list[RowMapping]:
        try:
            with self._session_factory() as session:
                return list(session.execute(statement, parameters).mappings().all())
        except SQLAlchemyError as error:
            raise FeedReadStoreError("feed operational store failed") from error


def _scope(scope_key: str) -> CatalogScope:
    if scope_key == "shared":
        return CatalogScope.shared()
    prefix, _, owner = scope_key.partition(":")
    if prefix != "user" or not owner:
        raise FeedReadStoreError("unsupported catalog scope in feed query")
    return CatalogScope.private(UUID(owner))
