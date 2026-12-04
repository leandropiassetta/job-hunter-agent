"""Repository ports for the shared catalog and tenant-owned operational state."""

from typing import Protocol
from uuid import UUID

from job_hunter.domain.applications import Application
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingObservation,
    SourceSyncState,
)
from job_hunter.domain.matching import (
    MatchEvaluation,
    ScoringPolicyVersion,
    UserJobMatch,
)


class JobCatalogRepository(Protocol):
    def lock_posting_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> None: ...

    def save_observation(self, observation: SourcePostingObservation) -> None: ...

    def get_observation(
        self,
        scope: CatalogScope,
        observation_id: UUID,
    ) -> SourcePostingObservation | None: ...

    def list_observations(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> list[SourcePostingObservation]: ...

    def save_posting(self, posting: SourcePosting) -> None: ...

    def get_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None: ...

    def get_posting_for_share(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None: ...

    def get_posting_by_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> SourcePosting | None: ...

    def list_postings(self, scope: CatalogScope) -> list[SourcePosting]: ...

    def list_postings_by_source(
        self,
        scope: CatalogScope,
        source_id: str,
    ) -> list[SourcePosting]: ...

    def lock_duplicate_key(self, scope: CatalogScope, duplicate_key: str) -> None: ...

    def list_postings_by_duplicate_key(
        self,
        scope: CatalogScope,
        duplicate_key: str,
    ) -> list[SourcePosting]: ...

    def get_opportunity_for_update(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None: ...

    def save_opportunity(self, opportunity: Opportunity) -> None: ...

    def get_opportunity(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None: ...

    def get_opportunity_for_share(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None: ...

    def get_opportunity_by_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> Opportunity | None: ...

    def list_opportunities(self, scope: CatalogScope) -> list[Opportunity]: ...


class SourceSyncStateRepository(Protocol):
    def save(self, state: SourceSyncState) -> None: ...

    def get(self, source_id: str) -> SourceSyncState | None: ...

    def list_all(self) -> list[SourceSyncState]: ...


class UserJobMatchRepository(Protocol):
    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None: ...

    def save_evaluation(self, evaluation: MatchEvaluation) -> None: ...

    def get_evaluation(self, user_id: UUID, evaluation_id: UUID) -> MatchEvaluation | None: ...

    def get_evaluation_by_request(
        self,
        user_id: UUID,
        evaluation_request_id: UUID,
    ) -> MatchEvaluation | None: ...

    def list_evaluations(self, user_id: UUID, match_id: UUID) -> list[MatchEvaluation]: ...

    def save_match(self, match: UserJobMatch) -> None: ...

    def get_match(self, user_id: UUID, opportunity_id: UUID) -> UserJobMatch | None: ...

    def list_matches(self, user_id: UUID) -> list[UserJobMatch]: ...

    def list_matches_page(
        self,
        user_id: UUID,
        *,
        after_opportunity_id: UUID | None,
        limit: int,
    ) -> list[UserJobMatch]: ...


class ScoringPolicyVersionRepository(Protocol):
    def save(self, policy: ScoringPolicyVersion) -> None: ...

    def get(self, scoring_policy_version_id: UUID) -> ScoringPolicyVersion | None: ...

    def get_by_identity(
        self,
        policy_id: str,
        revision: int,
    ) -> ScoringPolicyVersion | None: ...


class ApplicationRepository(Protocol):
    def save(self, application: Application) -> None: ...

    def get(self, user_id: UUID, application_id: UUID) -> Application | None: ...

    def list_for_user(self, user_id: UUID) -> list[Application]: ...
