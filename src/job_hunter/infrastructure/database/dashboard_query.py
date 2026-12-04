"""PostgreSQL read adapter for the local dashboard."""

from __future__ import annotations

import base64
import binascii
from collections.abc import Mapping
from datetime import datetime
from enum import StrEnum
from typing import Any
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, ValidationError
from sqlalchemy import Engine, RowMapping, text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.orm import Session, sessionmaker

from job_hunter.application.dashboard import (
    DashboardFilters,
    DashboardQueryRepository,
    DashboardSession,
    EvaluationCounts,
    ManualApplicationSummary,
    OpportunityCounts,
    OpportunityDetail,
    OpportunityPage,
    OpportunitySummary,
    SourceStatus,
    source_error_category,
)
from job_hunter.domain.catalog import SourcePostingContent
from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
    OpportunityDecision,
    PriorityLevel,
    Seniority,
    WorkMode,
)
from job_hunter.domain.matching import MatchScoreReason


class DashboardQueryError(RuntimeError):
    """Base error for dashboard read failures."""


class InvalidDashboardCursorError(DashboardQueryError):
    """Raised when a pagination cursor is malformed or unsupported."""


class DashboardReadStoreError(DashboardQueryError):
    """Raised when the operational read store cannot serve a dashboard query."""


class _Cursor(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)

    score_key: float
    updated_at: AwareDatetime
    opportunity_id: UUID


_BASE_SELECT = """
    SELECT
        opportunity.opportunity_id,
        opportunity.scope_key,
        opportunity.updated_at AS opportunity_updated_at,
        opportunity.human_review_required AS opportunity_review_required,
        primary_posting.source_posting_id,
        primary_posting.source_id,
        primary_posting.original_url,
        primary_posting.first_discovered_at,
        primary_posting.last_observed_at,
        primary_posting.availability,
        primary_posting.source_published_at,
        primary_posting.content,
        (
            SELECT count(*)
            FROM catalog_opportunity_postings AS membership_count
            WHERE
                membership_count.opportunity_id = opportunity.opportunity_id
                AND membership_count.scope_key = opportunity.scope_key
        ) AS source_count,
        match.analysis_status,
        evaluation.evaluation_id,
        evaluation.evaluated_at,
        evaluation.overall_score,
        evaluation.priority,
        evaluation.recommendation,
        evaluation.confidence,
        evaluation.human_review_required AS evaluation_review_required,
        COALESCE(state.decision, 'new') AS decision,
        COALESCE(state.revision, 0) AS decision_revision,
        (
            SELECT count(*)
            FROM manual_applications AS application_count
            WHERE
                application_count.user_id = :user_id
                AND application_count.opportunity_id = opportunity.opportunity_id
        ) AS application_count
    FROM catalog_opportunities AS opportunity
    JOIN LATERAL (
        SELECT
            posting.source_posting_id,
            posting.source_id,
            posting.original_url,
            posting.first_discovered_at,
            posting.last_observed_at,
            posting.availability,
            observation.source_published_at,
            observation.content
        FROM catalog_opportunity_postings AS membership
        JOIN catalog_source_postings AS posting
            ON posting.source_posting_id = membership.source_posting_id
            AND posting.scope_key = membership.scope_key
        JOIN catalog_source_posting_observations AS observation
            ON observation.observation_id = posting.current_observation_id
        WHERE
            membership.opportunity_id = opportunity.opportunity_id
            AND membership.scope_key = opportunity.scope_key
        -- Select the same current content as the scorer, independent of verification time.
        ORDER BY observation.observed_at DESC, observation.observation_id DESC
        LIMIT 1
    ) AS primary_posting ON TRUE
    LEFT JOIN matching_user_job_matches AS match
        ON match.user_id = :user_id
        AND match.opportunity_id = opportunity.opportunity_id
    LEFT JOIN matching_evaluations AS evaluation
        ON evaluation.evaluation_id = match.current_evaluation_id
    LEFT JOIN user_opportunity_states AS state
        ON state.user_id = :user_id
        AND state.opportunity_id = opportunity.opportunity_id
"""


# Applications are always the principal's own (`:user_id`), never another user's.
_HAS_APPLICATION = """
    EXISTS (
        SELECT 1
        FROM manual_applications AS own_application
        WHERE
            own_application.user_id = :user_id
            AND own_application.opportunity_id = opportunity.opportunity_id
    )
"""

# Counts run over the list's own base and visible scope, so a count and the
# matching filtered list always agree.
_OVERVIEW_SELECT = """
    SELECT
        count(*) AS total,
        count(*) FILTER (WHERE visible.availability = 'open') AS open,
        count(*) FILTER (WHERE visible.recommendation = 'recommended') AS recommended,
        count(*) FILTER (WHERE visible.decision = 'saved') AS saved,
        count(*) FILTER (WHERE visible.decision = 'interested') AS interested,
        count(*) FILTER (WHERE visible.application_count > 0) AS applied,
        {new_since} AS new_since,
        count(*) FILTER (WHERE visible.analysis_status = 'completed') AS completed,
        count(*) FILTER (WHERE visible.analysis_status = 'pending') AS pending,
        count(*) FILTER (WHERE visible.analysis_status = 'stale') AS stale,
        count(*) FILTER (WHERE visible.analysis_status = 'failed') AS failed,
        count(*) FILTER (WHERE visible.analysis_status = 'archived') AS archived,
        count(*) FILTER (WHERE visible.analysis_status IS NULL) AS not_evaluated
    FROM (
        {base}
        WHERE opportunity.scope_key IN ('shared', :private_scope)
    ) AS visible
"""


def _encode_cursor(summary: OpportunitySummary, updated_at: datetime) -> str:
    payload = (
        _Cursor(
            score_key=summary.overall_score if summary.overall_score is not None else -1.0,
            updated_at=updated_at,
            opportunity_id=summary.opportunity_id,
        )
        .model_dump_json()
        .encode()
    )
    return base64.urlsafe_b64encode(payload).decode().rstrip("=")


def _decode_cursor(value: str) -> _Cursor:
    try:
        padded = value + "=" * (-len(value) % 4)
        payload = base64.urlsafe_b64decode(padded.encode())
        return _Cursor.model_validate_json(payload)
    except (ValueError, ValidationError, binascii.Error) as error:
        raise InvalidDashboardCursorError("dashboard cursor is invalid") from error


def _optional_enum[EnumT: StrEnum](
    enum_type: type[EnumT],
    value: object,
) -> EnumT | None:
    if value is None:
        return None
    return enum_type(str(value))


def _content(row: RowMapping) -> SourcePostingContent:
    try:
        return SourcePostingContent.model_validate(row["content"])
    except ValidationError as error:
        raise DashboardReadStoreError("dashboard source posting content is invalid") from error


def _summary(row: RowMapping) -> OpportunitySummary:
    content = _content(row)
    try:
        evaluation_review = row["evaluation_review_required"]
        return OpportunitySummary(
            opportunity_id=row["opportunity_id"],
            scope_key=str(row["scope_key"]),
            source_posting_id=row["source_posting_id"],
            source_id=str(row["source_id"]),
            source_count=int(row["source_count"]),
            title=content.title,
            company=content.company,
            country_code=content.country_code,
            city=content.city,
            region=content.region,
            work_mode=WorkMode(content.work_mode),
            contract_type=ContractType(content.contract_type),
            seniority=Seniority(content.seniority),
            job_language=content.job_language,
            availability=JobAvailability(str(row["availability"])),
            original_url=(str(row["original_url"]) if row["original_url"] is not None else None),
            source_published_at=row["source_published_at"],
            first_discovered_at=row["first_discovered_at"],
            last_observed_at=row["last_observed_at"],
            overall_score=(
                float(row["overall_score"]) if row["overall_score"] is not None else None
            ),
            priority=_optional_enum(PriorityLevel, row["priority"]),
            recommendation=_optional_enum(
                MatchRecommendation,
                row["recommendation"],
            ),
            analysis_status=_optional_enum(
                MatchAnalysisStatus,
                row["analysis_status"],
            ),
            confidence=_optional_enum(ConfidenceLevel, row["confidence"]),
            evaluation_id=row["evaluation_id"],
            evaluated_at=row["evaluated_at"],
            human_review_required=(
                bool(evaluation_review)
                if evaluation_review is not None
                else bool(row["opportunity_review_required"])
            ),
            decision=OpportunityDecision(str(row["decision"])),
            decision_revision=int(row["decision_revision"]),
            application_count=int(row["application_count"]),
            applied=int(row["application_count"]) > 0,
        )
    except (ValidationError, ValueError, TypeError) as error:
        raise DashboardReadStoreError("dashboard opportunity row is invalid") from error


class SqlAlchemyDashboardQueryRepository(DashboardQueryRepository):
    def __init__(self, engine: Engine) -> None:
        self._session_factory = sessionmaker(
            bind=engine,
            autoflush=False,
            expire_on_commit=False,
        )

    def get_session(self, user_id: UUID) -> DashboardSession | None:
        statement = text(
            """
            SELECT
                profile_user.user_id,
                profile_user.display_name,
                resume.version_number AS active_resume_version,
                preference.version_number AS active_preference_version
            FROM profile_users AS profile_user
            LEFT JOIN profile_resume_versions AS resume
                ON resume.resume_version_id = profile_user.active_resume_version_id
            LEFT JOIN profile_preference_versions AS preference
                ON preference.preference_version_id =
                    profile_user.active_preference_version_id
            WHERE profile_user.user_id = :user_id
            """
        )
        with self._session_factory() as session:
            row = self._one_or_none(session, statement, {"user_id": user_id})
        if row is None:
            return None
        return DashboardSession(
            user_id=row["user_id"],
            display_name=str(row["display_name"]),
            active_resume_version=(
                int(row["active_resume_version"])
                if row["active_resume_version"] is not None
                else None
            ),
            active_preference_version=(
                int(row["active_preference_version"])
                if row["active_preference_version"] is not None
                else None
            ),
        )

    def list_opportunities(
        self,
        user_id: UUID,
        *,
        filters: DashboardFilters,
        cursor: str | None,
        limit: int,
    ) -> OpportunityPage:
        private_scope = f"user:{user_id}"
        conditions = [
            "opportunity.scope_key IN ('shared', :private_scope)",
        ]
        parameters: dict[str, Any] = {
            "user_id": user_id,
            "private_scope": private_scope,
            "limit": limit + 1,
        }
        if filters.decision is not None:
            conditions.append("COALESCE(state.decision, 'new') = :decision")
            parameters["decision"] = filters.decision.value
        if filters.availability is not None:
            conditions.append("primary_posting.availability = :availability")
            parameters["availability"] = filters.availability.value
        if filters.analysis_status is not None:
            conditions.append("match.analysis_status = :analysis_status")
            parameters["analysis_status"] = filters.analysis_status.value
        if filters.recommendation is not None:
            conditions.append("evaluation.recommendation = :recommendation")
            parameters["recommendation"] = filters.recommendation.value
        if filters.applied is not None:
            conditions.append(("" if filters.applied else "NOT ") + _HAS_APPLICATION)
        if filters.search is not None and filters.search.strip():
            conditions.append(
                """
                (
                    lower(primary_posting.content->>'title') LIKE :search
                    OR lower(primary_posting.content->>'company') LIKE :search
                    OR lower(primary_posting.content->>'description') LIKE :search
                )
                """
            )
            parameters["search"] = f"%{filters.search.strip().casefold()}%"
        if cursor is not None:
            decoded = _decode_cursor(cursor)
            conditions.append(
                """
                (
                    COALESCE(evaluation.overall_score, -1),
                    opportunity.updated_at,
                    opportunity.opportunity_id
                ) < (:cursor_score, :cursor_updated_at, :cursor_opportunity_id)
                """
            )
            parameters.update(
                {
                    "cursor_score": decoded.score_key,
                    "cursor_updated_at": decoded.updated_at,
                    "cursor_opportunity_id": decoded.opportunity_id,
                }
            )

        statement = text(
            _BASE_SELECT
            + "\nWHERE "
            + " AND ".join(conditions)
            + """
            ORDER BY
                COALESCE(evaluation.overall_score, -1) DESC,
                opportunity.updated_at DESC,
                opportunity.opportunity_id DESC
            LIMIT :limit
            """
        )
        with self._session_factory() as session:
            rows = self._all(session, statement, parameters)
        has_next = len(rows) > limit
        visible_rows = rows[:limit]
        items = tuple(_summary(row) for row in visible_rows)
        next_cursor = None
        if has_next and items:
            next_cursor = _encode_cursor(
                items[-1],
                visible_rows[-1]["opportunity_updated_at"],
            )
        return OpportunityPage(items=items, next_cursor=next_cursor)

    def get_overview(
        self,
        user_id: UUID,
        *,
        new_since: datetime | None,
    ) -> tuple[OpportunityCounts, EvaluationCounts]:
        parameters: dict[str, Any] = {"user_id": user_id, "private_scope": f"user:{user_id}"}
        new_since_column = "NULL"
        if new_since is not None:
            new_since_column = "count(*) FILTER (WHERE visible.first_discovered_at > :new_since)"
            parameters["new_since"] = new_since
        statement = text(_OVERVIEW_SELECT.format(new_since=new_since_column, base=_BASE_SELECT))
        with self._session_factory() as session:
            row = self._one_or_none(session, statement, parameters)
        if row is None:
            raise DashboardReadStoreError("dashboard overview returned no row")
        try:
            return (
                OpportunityCounts(
                    total=int(row["total"]),
                    open=int(row["open"]),
                    recommended=int(row["recommended"]),
                    saved=int(row["saved"]),
                    interested=int(row["interested"]),
                    applied=int(row["applied"]),
                    new_since=None if row["new_since"] is None else int(row["new_since"]),
                ),
                EvaluationCounts(
                    completed=int(row["completed"]),
                    pending=int(row["pending"]),
                    stale=int(row["stale"]),
                    failed=int(row["failed"]),
                    archived=int(row["archived"]),
                    not_evaluated=int(row["not_evaluated"]),
                ),
            )
        except (ValidationError, ValueError, TypeError) as error:
            raise DashboardReadStoreError("dashboard overview row is invalid") from error

    def list_source_states(self) -> tuple[SourceStatus, ...]:
        # Cursor, ETag, Last-Modified and job ids stay internal; the error code
        # leaves only as its public category.
        statement = text(
            """
            SELECT
                source_id,
                last_attempt_at,
                last_remote_success_at,
                last_data_change_at,
                next_allowed_at,
                consecutive_failures,
                last_error_code
            FROM source_sync_states
            ORDER BY source_id
            """
        )
        with self._session_factory() as session:
            rows = self._all(session, statement, {})
        try:
            return tuple(
                SourceStatus(
                    source_id=str(row["source_id"]),
                    last_attempt_at=row["last_attempt_at"],
                    last_remote_success_at=row["last_remote_success_at"],
                    last_data_change_at=row["last_data_change_at"],
                    next_allowed_at=row["next_allowed_at"],
                    consecutive_failures=int(row["consecutive_failures"]),
                    last_error_category=source_error_category(
                        None if row["last_error_code"] is None else str(row["last_error_code"])
                    ),
                )
                for row in rows
            )
        except (ValidationError, ValueError, TypeError) as error:
            raise DashboardReadStoreError("source state row is invalid") from error

    def get_opportunity(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> OpportunityDetail | None:
        statement = text(
            _BASE_SELECT
            + """
            WHERE
                opportunity.opportunity_id = :opportunity_id
                AND opportunity.scope_key IN ('shared', :private_scope)
            """
        )
        parameters = {
            "user_id": user_id,
            "opportunity_id": opportunity_id,
            "private_scope": f"user:{user_id}",
        }
        with self._session_factory() as session:
            row = self._one_or_none(session, statement, parameters)
            if row is None:
                return None
            applications = self._applications(session, user_id, opportunity_id)
            evaluation = self._evaluation(session, user_id, opportunity_id)

        summary = _summary(row)
        content = _content(row)
        if evaluation is None:
            return OpportunityDetail(
                opportunity=summary,
                description=content.description,
                requirements=content.requirements,
                salary_references=content.salary_references,
                applications=applications,
            )
        try:
            return OpportunityDetail(
                opportunity=summary,
                description=content.description,
                requirements=content.requirements,
                salary_references=content.salary_references,
                evaluation_summary=str(evaluation["summary"]),
                interview_potential_heuristic=(
                    None
                    if evaluation["interview_potential_heuristic"] is None
                    else float(evaluation["interview_potential_heuristic"])
                ),
                score_reasons=tuple(
                    MatchScoreReason.model_validate(item) for item in evaluation["score_reasons"]
                ),
                strengths=tuple(evaluation["strengths"]),
                transferable_skills=tuple(evaluation["transferable_skills"]),
                gaps=tuple(evaluation["gaps"]),
                risks=tuple(evaluation["risks"]),
                critical_questions=tuple(evaluation["critical_questions"]),
                review_reasons=tuple(evaluation["review_reasons"]),
                recommended_despite_stack_difference=bool(
                    evaluation["recommended_despite_stack_difference"]
                ),
                applications=applications,
            )
        except (ValidationError, ValueError, TypeError) as error:
            raise DashboardReadStoreError("dashboard evaluation row is invalid") from error

    def _applications(
        self,
        session: Session,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> tuple[ManualApplicationSummary, ...]:
        statement = text(
            """
            SELECT
                application.application_id,
                application.source_posting_id,
                posting.source_id,
                application.applied_at,
                application.recorded_at,
                application.note
            FROM manual_applications AS application
            JOIN catalog_source_postings AS posting
                ON posting.source_posting_id = application.source_posting_id
            WHERE
                application.user_id = :user_id
                AND application.opportunity_id = :opportunity_id
            ORDER BY application.applied_at, application.application_id
            """
        )
        rows = self._all(
            session,
            statement,
            {"user_id": user_id, "opportunity_id": opportunity_id},
        )
        return tuple(
            ManualApplicationSummary(
                application_id=row["application_id"],
                source_posting_id=row["source_posting_id"],
                source_id=str(row["source_id"]),
                applied_at=row["applied_at"],
                recorded_at=row["recorded_at"],
                note=str(row["note"]) if row["note"] is not None else None,
            )
            for row in rows
        )

    def _evaluation(
        self,
        session: Session,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> RowMapping | None:
        statement = text(
            """
            SELECT
                evaluation.summary,
                evaluation.interview_potential_heuristic,
                evaluation.score_reasons,
                evaluation.strengths,
                evaluation.transferable_skills,
                evaluation.gaps,
                evaluation.risks,
                evaluation.critical_questions,
                evaluation.review_reasons,
                evaluation.recommended_despite_stack_difference
            FROM matching_user_job_matches AS match
            JOIN matching_evaluations AS evaluation
                ON evaluation.evaluation_id = match.current_evaluation_id
            WHERE
                match.user_id = :user_id
                AND match.opportunity_id = :opportunity_id
            """
        )
        return self._one_or_none(
            session,
            statement,
            {"user_id": user_id, "opportunity_id": opportunity_id},
        )

    @staticmethod
    def _all(
        session: Session,
        statement: Any,
        parameters: Mapping[str, Any],
    ) -> list[RowMapping]:
        try:
            return list(session.execute(statement, parameters).mappings().all())
        except SQLAlchemyError as error:
            raise DashboardReadStoreError("dashboard operational store failed") from error

    @staticmethod
    def _one_or_none(
        session: Session,
        statement: Any,
        parameters: Mapping[str, Any],
    ) -> RowMapping | None:
        try:
            return session.execute(statement, parameters).mappings().one_or_none()
        except SQLAlchemyError as error:
            raise DashboardReadStoreError("dashboard operational store failed") from error
