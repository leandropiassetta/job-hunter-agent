"""SQLAlchemy adapters for reproducible matching records."""

from __future__ import annotations

from collections.abc import Callable
from uuid import UUID

from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session

from job_hunter.application.matching_errors import (
    MatchingConflictError,
    MatchingDuplicateError,
    MatchingPersistenceError,
)
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import (
    ConfidenceLevel,
    MatchAnalysisStatus,
    MatchRecommendation,
    PriorityLevel,
)
from job_hunter.domain.matching import (
    MatchEvaluation,
    MatchEvaluationEvidence,
    MatchEvaluationInput,
    MatchScoreComponent,
    MatchScoreReason,
    ScoringPolicyVersion,
    UserJobMatch,
)
from job_hunter.infrastructure.database.errors import raise_matching_store_error
from job_hunter.infrastructure.database.matching_models import (
    MatchingEvaluationEvidenceRecord,
    MatchingEvaluationRecord,
    MatchingScoringPolicyVersionRecord,
    MatchingUserJobMatchRecord,
)


def _store_call[ResultT](operation: Callable[[], ResultT]) -> ResultT:
    try:
        return operation()
    except SQLAlchemyError as error:
        raise_matching_store_error(error)


def _scope(scope_key: str, user_id: UUID) -> CatalogScope:
    if scope_key == "shared":
        return CatalogScope.shared()
    expected = f"user:{user_id}"
    if scope_key == expected:
        return CatalogScope.private(user_id)
    raise MatchingPersistenceError("stored matching scope is invalid")


def _policy_from_record(
    record: MatchingScoringPolicyVersionRecord,
) -> ScoringPolicyVersion:
    try:
        return ScoringPolicyVersion(
            scoring_policy_version_id=record.scoring_policy_version_id,
            policy_id=record.policy_id,
            revision=record.revision,
            schema_version=record.schema_version,
            effective_from=record.effective_from,
            canonical_rules_json=record.canonical_rules_json,
            rules_sha256=record.rules_sha256,
            created_at=record.created_at,
        )
    except (ValidationError, ValueError) as error:
        raise MatchingPersistenceError("stored scoring policy is invalid") from error


def _match_from_record(record: MatchingUserJobMatchRecord) -> UserJobMatch:
    try:
        return UserJobMatch(
            match_id=record.match_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=_scope(record.opportunity_scope_key, record.user_id),
            analysis_status=MatchAnalysisStatus(record.analysis_status),
            recommendation=MatchRecommendation(record.recommendation),
            current_evaluation_id=record.current_evaluation_id,
            created_at=record.created_at,
            updated_at=record.updated_at,
        )
    except (ValidationError, ValueError) as error:
        raise MatchingPersistenceError("stored user job match is invalid") from error


def _evaluation_from_records(
    record: MatchingEvaluationRecord,
    evidence_records: list[MatchingEvaluationEvidenceRecord],
) -> MatchEvaluation:
    scope = _scope(record.opportunity_scope_key, record.user_id)
    evidence = tuple(
        MatchEvaluationEvidence(
            source_posting_id=item.source_posting_id,
            source_posting_observation_id=item.source_posting_observation_id,
            payload_sha256=item.payload_sha256,
        )
        for item in evidence_records
    )
    try:
        matching_input = MatchEvaluationInput(
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=scope,
            resume_version_id=record.resume_version_id,
            preference_version_id=record.preference_version_id,
            scoring_policy_version_id=record.scoring_policy_version_id,
            algorithm_version=record.algorithm_version,
            freshness_rule_id=record.freshness_rule_id,
            reference_time=record.reference_time,
            evidence=evidence,
            input_sha256=record.input_sha256,
        )
        return MatchEvaluation(
            evaluation_id=record.evaluation_id,
            evaluation_request_id=record.evaluation_request_id,
            match_id=record.match_id,
            user_id=record.user_id,
            opportunity_id=record.opportunity_id,
            opportunity_scope=scope,
            matching_input=matching_input,
            evaluated_at=record.evaluated_at,
            overall_score=record.overall_score,
            score_components=tuple(
                MatchScoreComponent.model_validate(item) for item in record.score_components
            ),
            interview_potential_heuristic=record.interview_potential_heuristic,
            priority=PriorityLevel(record.priority),
            recommendation=MatchRecommendation(record.recommendation),
            summary=record.summary,
            score_reasons=tuple(
                MatchScoreReason.model_validate(item) for item in record.score_reasons
            ),
            strengths=tuple(record.strengths),
            transferable_skills=tuple(record.transferable_skills),
            gaps=tuple(record.gaps),
            risks=tuple(record.risks),
            critical_questions=tuple(record.critical_questions),
            confidence=ConfidenceLevel(record.confidence),
            confidence_reasons=tuple(record.confidence_reasons),
            human_review_required=record.human_review_required,
            review_reasons=tuple(record.review_reasons),
            recommended_despite_stack_difference=(record.recommended_despite_stack_difference),
        )
    except (ValidationError, ValueError) as error:
        raise MatchingPersistenceError("stored matching evaluation is invalid") from error


class SqlAlchemyScoringPolicyVersionRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def save(self, policy: ScoringPolicyVersion) -> None:
        existing = self.get(policy.scoring_policy_version_id)
        if existing is not None:
            if existing == policy:
                return
            raise MatchingConflictError("scoring policy identifier cannot be changed")
        self._session.add(
            MatchingScoringPolicyVersionRecord(
                scoring_policy_version_id=policy.scoring_policy_version_id,
                policy_id=policy.policy_id,
                revision=policy.revision,
                schema_version=policy.schema_version,
                effective_from=policy.effective_from,
                canonical_rules_json=policy.canonical_rules_json,
                rules_sha256=policy.rules_sha256,
                created_at=policy.created_at,
            )
        )
        self._flush()

    def get(self, scoring_policy_version_id: UUID) -> ScoringPolicyVersion | None:
        record = _store_call(
            lambda: self._session.get(
                MatchingScoringPolicyVersionRecord,
                scoring_policy_version_id,
            )
        )
        return _policy_from_record(record) if record is not None else None

    def get_by_identity(
        self,
        policy_id: str,
        revision: int,
    ) -> ScoringPolicyVersion | None:
        statement = select(MatchingScoringPolicyVersionRecord).where(
            MatchingScoringPolicyVersionRecord.policy_id == policy_id,
            MatchingScoringPolicyVersionRecord.revision == revision,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _policy_from_record(record) if record is not None else None

    def _flush(self) -> None:
        try:
            self._session.flush()
        except SQLAlchemyError as error:
            raise_matching_store_error(error)


class SqlAlchemyUserJobMatchRepository:
    def __init__(self, session: Session) -> None:
        self._session = session

    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None:
        identity = f"{user_id}:{opportunity_id}"
        statement = select(func.pg_advisory_xact_lock(func.hashtextextended(identity, 0)))
        _store_call(lambda: self._session.scalar(statement))

    def save_evaluation(self, evaluation: MatchEvaluation) -> None:
        existing = self.get_evaluation(evaluation.user_id, evaluation.evaluation_id)
        if existing is not None:
            if existing == evaluation:
                return
            raise MatchingConflictError(
                "evaluation identifier cannot be reused with different data"
            )
        request_owner = self.get_evaluation_by_request(
            evaluation.user_id,
            evaluation.evaluation_request_id,
        )
        if request_owner is not None:
            raise MatchingDuplicateError("evaluation request cannot create multiple evaluations")
        matching_input = evaluation.matching_input
        self._session.add(
            MatchingEvaluationRecord(
                evaluation_id=evaluation.evaluation_id,
                evaluation_request_id=evaluation.evaluation_request_id,
                match_id=evaluation.match_id,
                user_id=evaluation.user_id,
                opportunity_id=evaluation.opportunity_id,
                opportunity_scope_key=evaluation.opportunity_scope.key,
                resume_version_id=matching_input.resume_version_id,
                preference_version_id=matching_input.preference_version_id,
                scoring_policy_version_id=matching_input.scoring_policy_version_id,
                algorithm_version=matching_input.algorithm_version,
                freshness_rule_id=matching_input.freshness_rule_id,
                reference_time=matching_input.reference_time,
                input_sha256=matching_input.input_sha256,
                evaluated_at=evaluation.evaluated_at,
                overall_score=evaluation.overall_score,
                score_components=[
                    item.model_dump(mode="json") for item in evaluation.score_components
                ],
                interview_potential_heuristic=(evaluation.interview_potential_heuristic),
                priority=evaluation.priority.value,
                recommendation=evaluation.recommendation.value,
                summary=evaluation.summary,
                score_reasons=[item.model_dump(mode="json") for item in evaluation.score_reasons],
                strengths=list(evaluation.strengths),
                transferable_skills=list(evaluation.transferable_skills),
                gaps=list(evaluation.gaps),
                risks=list(evaluation.risks),
                critical_questions=list(evaluation.critical_questions),
                confidence=evaluation.confidence.value,
                confidence_reasons=list(evaluation.confidence_reasons),
                human_review_required=evaluation.human_review_required,
                review_reasons=list(evaluation.review_reasons),
                recommended_despite_stack_difference=(
                    evaluation.recommended_despite_stack_difference
                ),
            )
        )
        self._flush()
        for item in matching_input.evidence:
            self._session.add(
                MatchingEvaluationEvidenceRecord(
                    evaluation_id=evaluation.evaluation_id,
                    source_posting_id=item.source_posting_id,
                    source_posting_observation_id=(item.source_posting_observation_id),
                    opportunity_id=evaluation.opportunity_id,
                    opportunity_scope_key=evaluation.opportunity_scope.key,
                    payload_sha256=item.payload_sha256,
                )
            )
        self._flush()

    def get_evaluation(
        self,
        user_id: UUID,
        evaluation_id: UUID,
    ) -> MatchEvaluation | None:
        statement = select(MatchingEvaluationRecord).where(
            MatchingEvaluationRecord.user_id == user_id,
            MatchingEvaluationRecord.evaluation_id == evaluation_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        if record is None:
            return None
        return self._evaluation_with_evidence(record)

    def get_evaluation_by_request(
        self,
        user_id: UUID,
        evaluation_request_id: UUID,
    ) -> MatchEvaluation | None:
        statement = select(MatchingEvaluationRecord).where(
            MatchingEvaluationRecord.user_id == user_id,
            MatchingEvaluationRecord.evaluation_request_id == evaluation_request_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        if record is None:
            return None
        return self._evaluation_with_evidence(record)

    def list_evaluations(
        self,
        user_id: UUID,
        match_id: UUID,
    ) -> list[MatchEvaluation]:
        statement = (
            select(MatchingEvaluationRecord)
            .where(
                MatchingEvaluationRecord.user_id == user_id,
                MatchingEvaluationRecord.match_id == match_id,
            )
            .order_by(
                MatchingEvaluationRecord.evaluated_at,
                MatchingEvaluationRecord.evaluation_id,
            )
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [self._evaluation_with_evidence(record) for record in records]

    def save_match(self, match: UserJobMatch) -> None:
        identity_statement = select(MatchingUserJobMatchRecord.match_id).where(
            MatchingUserJobMatchRecord.user_id == match.user_id,
            MatchingUserJobMatchRecord.opportunity_id == match.opportunity_id,
        )
        identity_owner = _store_call(lambda: self._session.scalar(identity_statement))
        if identity_owner is not None and identity_owner != match.match_id:
            raise MatchingDuplicateError("user and opportunity already identify another match")
        record = _store_call(lambda: self._session.get(MatchingUserJobMatchRecord, match.match_id))
        if record is None:
            record = MatchingUserJobMatchRecord(
                match_id=match.match_id,
                user_id=match.user_id,
                opportunity_id=match.opportunity_id,
                opportunity_scope_key=match.opportunity_scope.key,
                analysis_status=match.analysis_status.value,
                recommendation=match.recommendation.value,
                current_evaluation_id=match.current_evaluation_id,
                created_at=match.created_at,
                updated_at=match.updated_at,
            )
            self._session.add(record)
        else:
            current = _match_from_record(record)
            if (
                current.user_id != match.user_id
                or current.opportunity_id != match.opportunity_id
                or current.opportunity_scope != match.opportunity_scope
            ):
                raise MatchingConflictError(
                    "match ownership, opportunity and scope cannot be changed"
                )
            if current.created_at != match.created_at:
                raise MatchingConflictError("match creation time cannot be changed")
            if match.updated_at < current.updated_at:
                raise MatchingConflictError("match update time cannot move backwards")
            record.analysis_status = match.analysis_status.value
            record.recommendation = match.recommendation.value
            record.current_evaluation_id = match.current_evaluation_id
            record.updated_at = match.updated_at
        self._flush()

    def get_match(self, user_id: UUID, opportunity_id: UUID) -> UserJobMatch | None:
        statement = select(MatchingUserJobMatchRecord).where(
            MatchingUserJobMatchRecord.user_id == user_id,
            MatchingUserJobMatchRecord.opportunity_id == opportunity_id,
        )
        record = _store_call(lambda: self._session.scalar(statement))
        return _match_from_record(record) if record is not None else None

    def list_matches(self, user_id: UUID) -> list[UserJobMatch]:
        statement = (
            select(MatchingUserJobMatchRecord)
            .where(MatchingUserJobMatchRecord.user_id == user_id)
            .order_by(MatchingUserJobMatchRecord.opportunity_id)
        )
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_match_from_record(record) for record in records]

    def list_matches_page(
        self,
        user_id: UUID,
        *,
        after_opportunity_id: UUID | None,
        limit: int,
    ) -> list[UserJobMatch]:
        statement = select(MatchingUserJobMatchRecord).where(
            MatchingUserJobMatchRecord.user_id == user_id
        )
        if after_opportunity_id is not None:
            statement = statement.where(
                MatchingUserJobMatchRecord.opportunity_id > after_opportunity_id
            )
        statement = statement.order_by(MatchingUserJobMatchRecord.opportunity_id).limit(limit)
        records = _store_call(lambda: self._session.scalars(statement).all())
        return [_match_from_record(record) for record in records]

    def _evaluation_with_evidence(
        self,
        record: MatchingEvaluationRecord,
    ) -> MatchEvaluation:
        statement = (
            select(MatchingEvaluationEvidenceRecord)
            .where(MatchingEvaluationEvidenceRecord.evaluation_id == record.evaluation_id)
            .order_by(
                MatchingEvaluationEvidenceRecord.source_posting_id,
                MatchingEvaluationEvidenceRecord.source_posting_observation_id,
            )
        )
        evidence_records = list(_store_call(lambda: self._session.scalars(statement).all()))
        return _evaluation_from_records(record, evidence_records)

    def _flush(self) -> None:
        try:
            self._session.flush()
        except SQLAlchemyError as error:
            raise_matching_store_error(error)
