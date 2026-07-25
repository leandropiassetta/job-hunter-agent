"""In-memory repository adapters used to validate SaaS domain contracts."""

from __future__ import annotations

from uuid import UUID

from job_hunter.domain.applications import Application
from job_hunter.domain.catalog import (
    Opportunity,
    SourcePosting,
    SourcePostingObservation,
    SourceSyncState,
)
from job_hunter.domain.matching import MatchEvaluation, UserJobMatch
from job_hunter.domain.models import DomainModel


def _copy[ModelT: DomainModel](model: ModelT) -> ModelT:
    return model.model_copy(deep=True)


class InMemoryJobCatalogRepository:
    def __init__(self) -> None:
        self._observations: dict[UUID, SourcePostingObservation] = {}
        self._postings: dict[UUID, SourcePosting] = {}
        self._posting_ids_by_identity: dict[tuple[str, str], UUID] = {}
        self._opportunities: dict[UUID, Opportunity] = {}

    def save_observation(self, observation: SourcePostingObservation) -> None:
        existing = self._observations.get(observation.observation_id)
        if existing is not None and existing != observation:
            raise ValueError("an observation identifier cannot be reused with different data")
        self._observations[observation.observation_id] = _copy(observation)

    def get_observation(self, observation_id: UUID) -> SourcePostingObservation | None:
        observation = self._observations.get(observation_id)
        return _copy(observation) if observation is not None else None

    def save_posting(self, posting: SourcePosting) -> None:
        for observation_id in posting.observation_ids:
            observation = self._observations.get(observation_id)
            if observation is None:
                raise ValueError("source posting references an unknown observation")
            if observation.source_posting_id != posting.source_posting_id:
                raise ValueError(
                    "source posting references an observation owned by another posting"
                )

        identity = posting.identity_key()
        identity_owner = self._posting_ids_by_identity.get(identity)
        if identity_owner is not None and identity_owner != posting.source_posting_id:
            raise ValueError("source and original id already identify another posting")

        existing = self._postings.get(posting.source_posting_id)
        if existing is not None and existing.identity_key() != identity:
            raise ValueError("source posting identity cannot be changed")
        if existing is not None and not set(existing.observation_ids).issubset(
            posting.observation_ids
        ):
            raise ValueError("source posting observation history is append-only")

        self._posting_ids_by_identity[identity] = posting.source_posting_id
        self._postings[posting.source_posting_id] = _copy(posting)

    def get_posting(self, source_posting_id: UUID) -> SourcePosting | None:
        posting = self._postings.get(source_posting_id)
        return _copy(posting) if posting is not None else None

    def get_posting_by_identity(self, source_id: str, original_id: str) -> SourcePosting | None:
        posting_id = self._posting_ids_by_identity.get((source_id, original_id))
        return self.get_posting(posting_id) if posting_id is not None else None

    def list_postings(self) -> list[SourcePosting]:
        postings = sorted(
            self._postings.values(),
            key=lambda item: (item.source_id, item.original_id),
        )
        return [_copy(item) for item in postings]

    def save_opportunity(self, opportunity: Opportunity) -> None:
        if any(item not in self._postings for item in opportunity.source_posting_ids):
            raise ValueError("opportunity references an unknown source posting")
        existing = self._opportunities.get(opportunity.opportunity_id)
        if existing is not None and not set(existing.source_posting_ids).issubset(
            opportunity.source_posting_ids
        ):
            raise ValueError("opportunity source posting history is append-only")
        self._opportunities[opportunity.opportunity_id] = _copy(opportunity)

    def get_opportunity(self, opportunity_id: UUID) -> Opportunity | None:
        opportunity = self._opportunities.get(opportunity_id)
        return _copy(opportunity) if opportunity is not None else None

    def list_opportunities(self) -> list[Opportunity]:
        return [
            _copy(item)
            for item in sorted(
                self._opportunities.values(),
                key=lambda opportunity: str(opportunity.opportunity_id),
            )
        ]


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
        self._matches: dict[UUID, UserJobMatch] = {}
        self._match_ids_by_user_and_opportunity: dict[tuple[UUID, UUID], UUID] = {}

    def save_evaluation(self, evaluation: MatchEvaluation) -> None:
        existing = self._evaluations.get(evaluation.evaluation_id)
        if existing is not None and existing != evaluation:
            raise ValueError("an evaluation identifier cannot be reused with different data")
        self._evaluations[evaluation.evaluation_id] = _copy(evaluation)

    def get_evaluation(self, user_id: UUID, evaluation_id: UUID) -> MatchEvaluation | None:
        evaluation = self._evaluations.get(evaluation_id)
        if evaluation is None or evaluation.user_id != user_id:
            return None
        return _copy(evaluation)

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
            if not set(existing.evaluation_ids).issubset(match.evaluation_ids):
                raise ValueError("match evaluation history is append-only")

        for evaluation_id in match.evaluation_ids:
            evaluation = self._evaluations.get(evaluation_id)
            if evaluation is None:
                raise ValueError("match references an unknown evaluation")
            if (
                evaluation.match_id != match.match_id
                or evaluation.user_id != match.user_id
                or evaluation.opportunity_id != match.opportunity_id
            ):
                raise ValueError("evaluation does not belong to the match")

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
