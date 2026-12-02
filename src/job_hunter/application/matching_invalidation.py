"""Versioned matching invalidation without user-opportunity cartesian scans."""

from __future__ import annotations

from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field

from job_hunter.application.matching import (
    ALGORITHM_VERSION,
    build_match_dependency_snapshot,
    build_scoring_policy_version,
    dependency_snapshot_from_evaluation,
    load_matching_opportunity,
    load_matching_profile,
    match_invalidation_causes,
)
from job_hunter.application.matching_errors import (
    MatchingNotFoundError,
    MatchingReferenceError,
)
from job_hunter.application.matching_projection import project_job_posting
from job_hunter.application.matching_uow import MatchingUnitOfWork, MatchingUnitOfWorkFactory
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.matching import (
    MatchDependencySnapshot,
    MatchEvaluation,
    MatchInvalidationCause,
    UserJobMatch,
)
from job_hunter.domain.models import DomainModel
from job_hunter.scoring.scorer import DeterministicScorer


class ImmutableInvalidationModel(DomainModel):
    model_config = ConfigDict(frozen=True)


class InspectMatchDependenciesCommand(ImmutableInvalidationModel):
    user_id: UUID
    opportunity_id: UUID
    opportunity_scope: CatalogScope
    inspected_at: AwareDatetime
    rules: BusinessRules
    algorithm_version: str = Field(default=ALGORITHM_VERSION, min_length=1)


class MatchInvalidationDecision(ImmutableInvalidationModel):
    match: UserJobMatch
    previous_evaluation: MatchEvaluation
    current_snapshot: MatchDependencySnapshot
    desired_snapshot: MatchDependencySnapshot
    causes: tuple[MatchInvalidationCause, ...]

    @property
    def stale(self) -> bool:
        return bool(self.causes)


class InitialMatchDecision(ImmutableInvalidationModel):
    """Desired dependencies of a pending match and its current evaluation, if any."""

    match: UserJobMatch | None
    current_evaluation: MatchEvaluation | None
    current_snapshot: MatchDependencySnapshot | None
    desired_snapshot: MatchDependencySnapshot

    @property
    def already_current(self) -> bool:
        return (
            self.current_snapshot is not None
            and self.current_snapshot.dependency_sha256 == self.desired_snapshot.dependency_sha256
        )


class UserMatchPage(ImmutableInvalidationModel):
    matches: tuple[UserJobMatch, ...]
    next_cursor: UUID | None = None


class MatchingInvalidationService:
    def __init__(
        self,
        unit_of_work_factory: MatchingUnitOfWorkFactory,
        *,
        scorer: DeterministicScorer | None = None,
    ) -> None:
        self._unit_of_work_factory = unit_of_work_factory
        self._scorer = scorer or DeterministicScorer()

    def list_user_matches(
        self,
        user_id: UUID,
        *,
        after_opportunity_id: UUID | None,
        limit: int,
    ) -> UserMatchPage:
        with self._unit_of_work_factory() as unit_of_work:
            matches = unit_of_work.matches.list_matches_page(
                user_id,
                after_opportunity_id=after_opportunity_id,
                limit=limit,
            )
        return UserMatchPage(
            matches=tuple(matches),
            next_cursor=matches[-1].opportunity_id if len(matches) == limit else None,
        )

    def inspect(
        self,
        command: InspectMatchDependenciesCommand,
    ) -> MatchInvalidationDecision:
        _require_accessible_scope(command)
        with self._unit_of_work_factory() as unit_of_work:
            match = unit_of_work.matches.get_match(
                command.user_id,
                command.opportunity_id,
            )
            if match is None or match.current_evaluation_id is None:
                raise MatchingNotFoundError("matching relationship has no current evaluation")
            evaluation = unit_of_work.matches.get_evaluation(
                command.user_id,
                match.current_evaluation_id,
            )
            if evaluation is None:
                raise MatchingReferenceError("current matching evaluation is missing")
            desired = self._desired_snapshot(unit_of_work, command)
            try:
                current = dependency_snapshot_from_evaluation(evaluation)
                causes = match_invalidation_causes(current, desired)
            except ValueError as error:
                raise MatchingReferenceError(
                    "matching dependency snapshot cannot be reconstructed"
                ) from error
            return MatchInvalidationDecision(
                match=match,
                previous_evaluation=evaluation,
                current_snapshot=current,
                desired_snapshot=desired,
                causes=causes,
            )

    def inspect_initial(
        self,
        command: InspectMatchDependenciesCommand,
    ) -> InitialMatchDecision:
        """Return the desired dependencies of a match that may not be evaluated yet."""

        _require_accessible_scope(command)
        with self._unit_of_work_factory() as unit_of_work:
            desired = self._desired_snapshot(unit_of_work, command)
            match = unit_of_work.matches.get_match(command.user_id, command.opportunity_id)
            evaluation = None
            current = None
            if match is not None and match.current_evaluation_id is not None:
                evaluation = unit_of_work.matches.get_evaluation(
                    command.user_id,
                    match.current_evaluation_id,
                )
                if evaluation is None:
                    raise MatchingReferenceError("current matching evaluation is missing")
                try:
                    current = dependency_snapshot_from_evaluation(evaluation)
                except ValueError as error:
                    raise MatchingReferenceError(
                        "matching dependency snapshot cannot be reconstructed"
                    ) from error
            return InitialMatchDecision(
                match=match,
                current_evaluation=evaluation,
                current_snapshot=current,
                desired_snapshot=desired,
            )

    def _desired_snapshot(
        self,
        unit_of_work: MatchingUnitOfWork,
        command: InspectMatchDependenciesCommand,
    ) -> MatchDependencySnapshot:
        profile = load_matching_profile(unit_of_work.profiles, command.user_id)
        opportunity, observations, postings = load_matching_opportunity(
            unit_of_work.catalog,
            command.opportunity_scope,
            command.opportunity_id,
        )
        job_projection = project_job_posting(opportunity, postings, observations)
        policy = build_scoring_policy_version(
            command.rules,
            created_at=command.inspected_at,
        )
        try:
            return build_match_dependency_snapshot(
                user_id=command.user_id,
                opportunity=opportunity,
                resume=profile.resume,
                preferences=profile.preferences,
                observations=tuple(observations),
                scoring_policy=policy,
                algorithm_version=command.algorithm_version,
                freshness_rule_id=self._scorer.freshness_rule_id(
                    job_projection,
                    command.rules,
                    evaluated_at=command.inspected_at,
                ),
            )
        except ValueError as error:
            raise MatchingReferenceError(
                "matching dependency snapshot cannot be reconstructed"
            ) from error


def _require_accessible_scope(command: InspectMatchDependenciesCommand) -> None:
    owner = command.opportunity_scope.owner_user_id
    if owner is not None and owner != command.user_id:
        raise MatchingReferenceError(
            "matching invalidation cannot access another user's opportunity"
        )
