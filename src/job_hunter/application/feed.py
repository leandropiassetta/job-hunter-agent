"""Typed read port for the automatic feed worker (ADR-0027)."""

from __future__ import annotations

from typing import Protocol
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict

from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.models import DomainModel


class ImmutableFeedModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class InitialMatchingCursor(ImmutableFeedModel):
    """Traversal position in the newest-change-first candidate order."""

    updated_at: AwareDatetime
    opportunity_id: UUID


class InitialMatchingCandidate(ImmutableFeedModel):
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    updated_at: AwareDatetime

    @property
    def cursor(self) -> InitialMatchingCursor:
        return InitialMatchingCursor(
            updated_at=self.updated_at,
            opportunity_id=self.opportunity_id,
        )


class FeedQuery(Protocol):
    """Read-only selection; every decision stays in the use cases."""

    def list_feed_users(self, *, after_user_id: UUID | None, limit: int) -> list[UUID]:
        """Users with active resume and preference versions, ordered by id."""
        ...

    def list_initial_matching_candidates(
        self,
        user_id: UUID,
        *,
        after: InitialMatchingCursor | None,
        limit: int,
    ) -> list[InitialMatchingCandidate]:
        """Visible opportunities without a current evaluation or an active job.

        Visible means shared or private to ``user_id``; at least one posting is
        not ``closed`` or ``unavailable``. Ordered by ``updated_at`` and
        ``opportunity_id`` descending, strictly after ``after``.
        """
        ...
