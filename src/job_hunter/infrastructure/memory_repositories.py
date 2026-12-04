"""In-memory repository adapters used to validate SaaS domain contracts."""

from __future__ import annotations

from copy import deepcopy
from uuid import UUID

from job_hunter.application.catalog_errors import (
    CatalogConflictError,
    CatalogDuplicateError,
    CatalogReferenceError,
)
from job_hunter.domain.applications import Application
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingObservation,
    SourceSyncState,
)
from job_hunter.domain.enums import JobAvailability
from job_hunter.domain.matching import (
    MatchEvaluation,
    ScoringPolicyVersion,
    UserJobMatch,
)
from job_hunter.domain.models import DomainModel


def _copy[ModelT: DomainModel](model: ModelT) -> ModelT:
    return model.model_copy(deep=True)


class InMemoryJobCatalogRepository:
    def __init__(self) -> None:
        self._observations: dict[UUID, SourcePostingObservation] = {}
        self._postings: dict[UUID, SourcePosting] = {}
        self._posting_ids_by_identity: dict[tuple[str, str, str], UUID] = {}
        self._opportunities: dict[UUID, Opportunity] = {}
        self._opportunity_ids_by_posting: dict[UUID, UUID] = {}

    def lock_posting_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> None:
        """Concurrency locks are intentionally not modeled by this test adapter."""

    def save_observation(self, observation: SourcePostingObservation) -> None:
        existing = self._observations.get(observation.observation_id)
        if existing is not None and existing != observation:
            raise CatalogConflictError(
                "an observation identifier cannot be reused with different data"
            )
        self._observations[observation.observation_id] = _copy(observation)

    def get_observation(
        self,
        scope: CatalogScope,
        observation_id: UUID,
    ) -> SourcePostingObservation | None:
        observation = self._observations.get(observation_id)
        if observation is None:
            return None
        posting = self._postings.get(observation.source_posting_id)
        if posting is None or posting.scope != scope:
            return None
        return _copy(observation)

    def list_observations(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> list[SourcePostingObservation]:
        posting = self._postings.get(source_posting_id)
        if posting is None or posting.scope != scope:
            return []
        observations = sorted(
            (
                item
                for item in self._observations.values()
                if item.source_posting_id == source_posting_id
            ),
            key=lambda item: (item.observed_at, str(item.observation_id)),
        )
        return [_copy(item) for item in observations]

    def save_posting(self, posting: SourcePosting) -> None:
        observation = self._observations.get(posting.current_observation_id)
        if observation is None:
            raise CatalogReferenceError("source posting references an unknown observation")
        if observation.source_posting_id != posting.source_posting_id:
            raise CatalogReferenceError(
                "source posting references an observation owned by another posting"
            )
        if observation.observed_at != posting.last_observed_at and not (
            posting.availability is JobAvailability.OPEN
            and observation.observed_at < posting.last_observed_at
            and posting.last_confirmed_open_at == posting.last_observed_at
        ):
            raise CatalogConflictError(
                "a source posting time after its current observation requires open confirmation"
            )
        if observation.content.availability != posting.availability:
            raise CatalogConflictError(
                "source posting availability must match its current observation"
            )
        if observation.original_url != posting.original_url:
            raise CatalogConflictError("source posting URL must match its current observation")

        identity = posting.identity_key()
        identity_owner = self._posting_ids_by_identity.get(identity)
        if identity_owner is not None and identity_owner != posting.source_posting_id:
            raise CatalogDuplicateError(
                "scope, source and original id already identify another posting"
            )

        existing = self._postings.get(posting.source_posting_id)
        if existing is not None and existing.identity_key() != identity:
            raise CatalogConflictError("source posting identity cannot be changed")
        if existing is not None and posting.first_discovered_at != existing.first_discovered_at:
            raise CatalogConflictError("source posting discovery time cannot be changed")
        if existing is not None and posting.last_observed_at < existing.last_observed_at:
            raise CatalogConflictError("source posting observation time cannot move backwards")
        if existing is not None and (
            posting.current_observation_id != existing.current_observation_id
        ):
            current = self._observations.get(existing.current_observation_id)
            if current is None:
                raise CatalogReferenceError("stored current observation is missing")
            if observation.observed_at <= existing.last_observed_at:
                raise CatalogConflictError(
                    "a new current observation must be later than the previous one"
                )

        self._posting_ids_by_identity[identity] = posting.source_posting_id
        self._postings[posting.source_posting_id] = _copy(posting)

    def get_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None:
        posting = self._postings.get(source_posting_id)
        if posting is None or posting.scope != scope:
            return None
        return _copy(posting)

    def get_posting_for_share(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> SourcePosting | None:
        return self.get_posting(scope, source_posting_id)

    def get_posting_by_identity(
        self,
        scope: CatalogScope,
        source_id: str,
        original_id: str,
    ) -> SourcePosting | None:
        posting_id = self._posting_ids_by_identity.get((scope.key, source_id, original_id))
        return self.get_posting(scope, posting_id) if posting_id is not None else None

    def list_postings(self, scope: CatalogScope) -> list[SourcePosting]:
        postings = sorted(
            (item for item in self._postings.values() if item.scope == scope),
            key=lambda item: (item.source_id, item.original_id),
        )
        return [_copy(item) for item in postings]

    def list_postings_by_source(
        self,
        scope: CatalogScope,
        source_id: str,
    ) -> list[SourcePosting]:
        return [item for item in self.list_postings(scope) if item.source_id == source_id]

    def lock_duplicate_key(self, scope: CatalogScope, duplicate_key: str) -> None:
        """Concurrency locks are not modeled by this test adapter."""

    def list_postings_by_duplicate_key(
        self,
        scope: CatalogScope,
        duplicate_key: str,
    ) -> list[SourcePosting]:
        return [item for item in self.list_postings(scope) if item.duplicate_key == duplicate_key]

    def get_opportunity_for_update(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        return self.get_opportunity(scope, opportunity_id)

    def save_opportunity(self, opportunity: Opportunity) -> None:
        for posting_id in opportunity.source_posting_ids:
            posting = self._postings.get(posting_id)
            if posting is None:
                raise CatalogReferenceError("opportunity references an unknown source posting")
            if posting.scope != opportunity.scope:
                raise CatalogReferenceError(
                    "opportunity cannot reference a source posting from another scope"
                )
            owner = self._opportunity_ids_by_posting.get(posting_id)
            if owner is not None and owner != opportunity.opportunity_id:
                raise CatalogDuplicateError("source posting already belongs to another opportunity")
        existing = self._opportunities.get(opportunity.opportunity_id)
        if existing is not None and existing.scope != opportunity.scope:
            raise CatalogConflictError("opportunity scope cannot be changed")
        if existing is not None and not set(existing.source_posting_ids).issubset(
            opportunity.source_posting_ids
        ):
            raise CatalogConflictError("opportunity source posting history is append-only")
        for posting_id in opportunity.source_posting_ids:
            self._opportunity_ids_by_posting[posting_id] = opportunity.opportunity_id
        self._opportunities[opportunity.opportunity_id] = _copy(opportunity)

    def get_opportunity(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        opportunity = self._opportunities.get(opportunity_id)
        if opportunity is None or opportunity.scope != scope:
            return None
        return _copy(opportunity)

    def get_opportunity_for_share(
        self,
        scope: CatalogScope,
        opportunity_id: UUID,
    ) -> Opportunity | None:
        return self.get_opportunity(scope, opportunity_id)

    def get_opportunity_by_posting(
        self,
        scope: CatalogScope,
        source_posting_id: UUID,
    ) -> Opportunity | None:
        opportunity_id = self._opportunity_ids_by_posting.get(source_posting_id)
        if opportunity_id is None:
            return None
        return self.get_opportunity(scope, opportunity_id)

    def list_opportunities(self, scope: CatalogScope) -> list[Opportunity]:
        return [
            _copy(item)
            for item in sorted(
                (item for item in self._opportunities.values() if item.scope == scope),
                key=lambda opportunity: str(opportunity.opportunity_id),
            )
        ]

    def _clone(self) -> InMemoryJobCatalogRepository:
        clone = InMemoryJobCatalogRepository()
        clone._observations = deepcopy(self._observations)
        clone._postings = deepcopy(self._postings)
        clone._posting_ids_by_identity = deepcopy(self._posting_ids_by_identity)
        clone._opportunities = deepcopy(self._opportunities)
        clone._opportunity_ids_by_posting = deepcopy(self._opportunity_ids_by_posting)
        return clone

    def _replace_from(self, source: InMemoryJobCatalogRepository) -> None:
        self._observations = deepcopy(source._observations)
        self._postings = deepcopy(source._postings)
        self._posting_ids_by_identity = deepcopy(source._posting_ids_by_identity)
        self._opportunities = deepcopy(source._opportunities)
        self._opportunity_ids_by_posting = deepcopy(source._opportunity_ids_by_posting)


class InMemorySourceSyncStateRepository:
    def __init__(self) -> None:
        self._states: dict[str, SourceSyncState] = {}

    def save(self, state: SourceSyncState) -> None:
        self._states[state.source_id] = _copy(state)

    def get(self, source_id: str) -> SourceSyncState | None:
        state = self._states.get(source_id)
        return _copy(state) if state is not None else None

    def list_all(self) -> list[SourceSyncState]:
        return [_copy(self._states[key]) for key in sorted(self._states)]


class InMemoryUserJobMatchRepository:
    def __init__(self) -> None:
        self._evaluations: dict[UUID, MatchEvaluation] = {}
        self._evaluation_ids_by_request: dict[tuple[UUID, UUID], UUID] = {}
        self._matches: dict[UUID, UserJobMatch] = {}
        self._match_ids_by_user_and_opportunity: dict[tuple[UUID, UUID], UUID] = {}

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        """No-op: one in-memory Unit of Work is not shared by concurrent writers."""

    def save_evaluation(self, evaluation: MatchEvaluation) -> None:
        existing = self._evaluations.get(evaluation.evaluation_id)
        if existing is not None and existing != evaluation:
            raise ValueError("an evaluation identifier cannot be reused with different data")
        request_key = (evaluation.user_id, evaluation.evaluation_request_id)
        request_owner = self._evaluation_ids_by_request.get(request_key)
        if request_owner is not None and request_owner != evaluation.evaluation_id:
            raise ValueError("an evaluation request cannot create multiple evaluations")
        self._evaluations[evaluation.evaluation_id] = _copy(evaluation)
        self._evaluation_ids_by_request[request_key] = evaluation.evaluation_id

    def get_evaluation(self, user_id: UUID, evaluation_id: UUID) -> MatchEvaluation | None:
        evaluation = self._evaluations.get(evaluation_id)
        if evaluation is None or evaluation.user_id != user_id:
            return None
        return _copy(evaluation)

    def get_evaluation_by_request(
        self,
        user_id: UUID,
        evaluation_request_id: UUID,
    ) -> MatchEvaluation | None:
        evaluation_id = self._evaluation_ids_by_request.get((user_id, evaluation_request_id))
        if evaluation_id is None:
            return None
        return self.get_evaluation(user_id, evaluation_id)

    def list_evaluations(self, user_id: UUID, match_id: UUID) -> list[MatchEvaluation]:
        evaluations = [
            item
            for item in self._evaluations.values()
            if item.user_id == user_id and item.match_id == match_id
        ]
        return [
            _copy(item)
            for item in sorted(
                evaluations,
                key=lambda item: (item.evaluated_at, str(item.evaluation_id)),
            )
        ]

    def save_match(self, match: UserJobMatch) -> None:
        key = (match.user_id, match.opportunity_id)
        key_owner = self._match_ids_by_user_and_opportunity.get(key)
        if key_owner is not None and key_owner != match.match_id:
            raise ValueError("user and opportunity already identify another match")

        existing = self._matches.get(match.match_id)
        if existing is not None:
            existing_key = (existing.user_id, existing.opportunity_id)
            if existing_key != key:
                raise ValueError("match ownership and opportunity cannot be changed")
            if existing.opportunity_scope != match.opportunity_scope:
                raise ValueError("match opportunity scope cannot be changed")

        if match.current_evaluation_id is not None:
            evaluation = self._evaluations.get(match.current_evaluation_id)
            if evaluation is None:
                raise ValueError("match references an unknown evaluation")
            if (
                evaluation.match_id != match.match_id
                or evaluation.user_id != match.user_id
                or evaluation.opportunity_id != match.opportunity_id
                or evaluation.opportunity_scope != match.opportunity_scope
            ):
                raise ValueError("evaluation does not belong to the match")
            if existing is not None and existing.current_evaluation_id is not None:
                previous = self._evaluations.get(existing.current_evaluation_id)
                if previous is None:
                    raise ValueError("stored match references an unknown evaluation")
                if evaluation.evaluated_at < previous.evaluated_at:
                    raise ValueError("current match evaluation cannot move backwards")

        self._match_ids_by_user_and_opportunity[key] = match.match_id
        self._matches[match.match_id] = _copy(match)

    def get_match(self, user_id: UUID, opportunity_id: UUID) -> UserJobMatch | None:
        match_id = self._match_ids_by_user_and_opportunity.get((user_id, opportunity_id))
        if match_id is None:
            return None
        return _copy(self._matches[match_id])

    def list_matches(self, user_id: UUID) -> list[UserJobMatch]:
        matches = [item for item in self._matches.values() if item.user_id == user_id]
        return [
            _copy(item) for item in sorted(matches, key=lambda match: str(match.opportunity_id))
        ]

    def list_matches_page(
        self,
        user_id: UUID,
        *,
        after_opportunity_id: UUID | None,
        limit: int,
    ) -> list[UserJobMatch]:
        matches = sorted(
            (
                item
                for item in self._matches.values()
                if item.user_id == user_id
                and (
                    after_opportunity_id is None
                    or item.opportunity_id.int > after_opportunity_id.int
                )
            ),
            key=lambda match: match.opportunity_id.int,
        )[:limit]
        return [_copy(item) for item in matches]

    def _clone(self) -> InMemoryUserJobMatchRepository:
        clone = InMemoryUserJobMatchRepository()
        clone._evaluations = deepcopy(self._evaluations)
        clone._evaluation_ids_by_request = deepcopy(self._evaluation_ids_by_request)
        clone._matches = deepcopy(self._matches)
        clone._match_ids_by_user_and_opportunity = deepcopy(self._match_ids_by_user_and_opportunity)
        return clone

    def _replace_from(self, source: InMemoryUserJobMatchRepository) -> None:
        self._evaluations = deepcopy(source._evaluations)
        self._evaluation_ids_by_request = deepcopy(source._evaluation_ids_by_request)
        self._matches = deepcopy(source._matches)
        self._match_ids_by_user_and_opportunity = deepcopy(
            source._match_ids_by_user_and_opportunity
        )


class InMemoryScoringPolicyVersionRepository:
    def __init__(self) -> None:
        self._policies: dict[UUID, ScoringPolicyVersion] = {}

    def save(self, policy: ScoringPolicyVersion) -> None:
        existing = self._policies.get(policy.scoring_policy_version_id)
        if existing is not None and existing != policy:
            raise ValueError("a scoring policy identifier cannot be changed")
        identity_owner = self.get_by_identity(policy.policy_id, policy.revision)
        if (
            identity_owner is not None
            and identity_owner.scoring_policy_version_id != policy.scoring_policy_version_id
        ):
            raise ValueError("a policy revision cannot identify different rules")
        self._policies[policy.scoring_policy_version_id] = _copy(policy)

    def get(self, scoring_policy_version_id: UUID) -> ScoringPolicyVersion | None:
        policy = self._policies.get(scoring_policy_version_id)
        return _copy(policy) if policy is not None else None

    def get_by_identity(
        self,
        policy_id: str,
        revision: int,
    ) -> ScoringPolicyVersion | None:
        for policy in self._policies.values():
            if policy.policy_id == policy_id and policy.revision == revision:
                return _copy(policy)
        return None

    def _clone(self) -> InMemoryScoringPolicyVersionRepository:
        clone = InMemoryScoringPolicyVersionRepository()
        clone._policies = deepcopy(self._policies)
        return clone

    def _replace_from(self, source: InMemoryScoringPolicyVersionRepository) -> None:
        self._policies = deepcopy(source._policies)


class InMemoryApplicationRepository:
    def __init__(self) -> None:
        self._applications: dict[UUID, Application] = {}

    def save(self, application: Application) -> None:
        existing = self._applications.get(application.application_id)
        if existing is not None and (
            existing.user_id != application.user_id
            or existing.opportunity_id != application.opportunity_id
        ):
            raise ValueError("application ownership and opportunity cannot be changed")
        if existing is not None and (
            application.transitions[: len(existing.transitions)] != existing.transitions
        ):
            raise ValueError("application transition history is append-only")
        self._applications[application.application_id] = _copy(application)

    def get(self, user_id: UUID, application_id: UUID) -> Application | None:
        application = self._applications.get(application_id)
        if application is None or application.user_id != user_id:
            return None
        return _copy(application)

    def list_for_user(self, user_id: UUID) -> list[Application]:
        applications = [item for item in self._applications.values() if item.user_id == user_id]
        return [
            _copy(item)
            for item in sorted(
                applications,
                key=lambda application: (application.created_at, str(application.application_id)),
            )
        ]
