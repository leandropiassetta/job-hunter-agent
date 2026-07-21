"""Consolidate explicitly correlated source observations without losing provenance."""

from __future__ import annotations

from collections import defaultdict
from collections.abc import Callable
from datetime import datetime
from enum import StrEnum
from typing import TypeVar, cast

from job_hunter.domain.enums import ConfidenceLevel, JobStatus
from job_hunter.domain.models import (
    ConfidenceAssessment,
    ConsolidatedFact,
    EvidenceClaim,
    EvidenceValue,
    JobPosting,
    Location,
    SourceObservation,
    utc_now,
)
from job_hunter.scoring.normalization import normalize_text

FieldGetter = Callable[[SourceObservation], object]
WinnerT = TypeVar("WinnerT")

_CONFIDENCE_RANK = {
    ConfidenceLevel.UNKNOWN: 0,
    ConfidenceLevel.LOW: 1,
    ConfidenceLevel.MEDIUM: 2,
    ConfidenceLevel.HIGH: 3,
}


class JobConsolidator:
    """Build a reconstructable current projection from source observations."""

    rule_id = "consolidation.highest-confidence-then-newest"
    rule_revision = 1

    def consolidate(
        self,
        observations: list[SourceObservation],
        *,
        consolidated_at: datetime | None = None,
    ) -> list[JobPosting]:
        grouped: dict[str, list[SourceObservation]] = defaultdict(list)
        for observation in observations:
            grouped[observation.job_group_key].append(observation)

        timestamp = consolidated_at or utc_now()
        return [
            self._consolidate_group(group_key, items, timestamp)
            for group_key, items in sorted(grouped.items())
        ]

    def _consolidate_group(
        self,
        group_key: str,
        observations: list[SourceObservation],
        timestamp: datetime,
    ) -> JobPosting:
        claims: list[EvidenceClaim] = []
        facts: dict[str, ConsolidatedFact] = {}
        winners: dict[str, SourceObservation] = {}

        scalar_fields: dict[str, FieldGetter] = {
            "title": lambda item: item.title,
            "company": lambda item: item.company,
            "location": lambda item: self._location_value(item.location),
            "work_mode": lambda item: item.work_mode,
            "contract_type": lambda item: item.contract_type,
            "seniority": lambda item: item.seniority,
            "description": lambda item: item.description,
            "primary_technology": lambda item: item.primary_technology,
            "job_language": lambda item: item.job_language,
            "is_open": lambda item: item.is_open,
            "relocation_required": lambda item: item.relocation_required,
            "published_at": lambda item: (
                item.source_published_at.isoformat() if item.source_published_at else None
            ),
        }

        for field_name, getter in scalar_fields.items():
            fact, field_claims, winner = self._consolidate_scalar(
                field_name,
                observations,
                getter,
                timestamp,
            )
            if fact is not None and winner is not None:
                facts[field_name] = fact
                claims.extend(field_claims)
                winners[field_name] = winner

        requirements, requirement_fact, requirement_claims = self._merge_list_field(
            "requirements", observations, lambda item: item.requirements, timestamp
        )
        technologies, technology_fact, technology_claims = self._merge_list_field(
            "technologies", observations, lambda item: item.technologies, timestamp
        )
        claims.extend(requirement_claims)
        claims.extend(technology_claims)
        if requirement_fact is not None:
            facts["requirements"] = requirement_fact
        if technology_fact is not None:
            facts["technologies"] = technology_fact

        fallback = max(observations, key=self._observation_priority)
        location_winner = winners.get("location", fallback)
        published_winner = winners.get("published_at")
        is_open = self._winner_value(winners, "is_open", fallback.is_open)
        critical_conflicts = {"title", "company", "location", "work_mode", "is_open"}
        review_required = any(
            facts[name].conflicting_claim_ids for name in critical_conflicts if name in facts
        )

        return JobPosting(
            group_key=group_key,
            observations=observations,
            evidence_claims=claims,
            consolidated_facts=facts,
            title=self._winner_value(winners, "title", fallback.title),
            company=self._winner_value(winners, "company", fallback.company),
            location=location_winner.location,
            work_mode=self._winner_value(winners, "work_mode", fallback.work_mode),
            contract_type=self._winner_value(winners, "contract_type", fallback.contract_type),
            seniority=self._winner_value(winners, "seniority", fallback.seniority),
            description=self._winner_value(winners, "description", fallback.description),
            requirements=requirements,
            technologies=technologies,
            primary_technology=self._winner_value(
                winners, "primary_technology", fallback.primary_technology
            ),
            job_language=self._winner_value(winners, "job_language", fallback.job_language),
            is_open=is_open,
            relocation_required=self._winner_value(
                winners, "relocation_required", fallback.relocation_required
            ),
            salary_references=[
                reference for item in observations for reference in item.salary_references
            ],
            published_at=published_winner.source_published_at if published_winner else None,
            first_collected_at=min(item.observed_at for item in observations),
            last_verified_at=max(item.last_verified_at for item in observations),
            status=JobStatus.EXPIRED if is_open is False else JobStatus.NEW,
            possible_duplicate=False,
            human_review_required=review_required,
        )

    def _consolidate_scalar(
        self,
        field_name: str,
        observations: list[SourceObservation],
        getter: FieldGetter,
        timestamp: datetime,
    ) -> tuple[ConsolidatedFact | None, list[EvidenceClaim], SourceObservation | None]:
        candidates: list[tuple[SourceObservation, object]] = []
        for observation in observations:
            value = getter(observation)
            if value is not None and value != "":
                candidates.append((observation, value))
        if not candidates:
            return None, [], None

        winner, winning_value = max(
            candidates, key=lambda item: self._observation_priority(item[0])
        )
        winning_normalized = self._normalize_value(winning_value)
        claims = [
            self._claim(field_name, observation, value, timestamp)
            for observation, value in candidates
        ]
        supporting = [
            claim.claim_id for claim in claims if claim.normalized_value == winning_normalized
        ]
        supporting_sources = {
            observation.source_id
            for observation, value in candidates
            if self._normalize_value(value) == winning_normalized
        }
        conflicting = [
            claim.claim_id for claim in claims if claim.normalized_value != winning_normalized
        ]
        confidence = self._fact_confidence(
            winner, len(supporting_sources), bool(conflicting), timestamp
        )
        fact = ConsolidatedFact(
            field_name=field_name,
            value=self._evidence_value(winning_value),
            supporting_claim_ids=supporting,
            conflicting_claim_ids=conflicting,
            confidence=confidence,
            resolution_rule_id=self.rule_id,
            resolution_rule_revision=self.rule_revision,
            consolidated_at=timestamp,
        )
        return fact, claims, winner

    def _merge_list_field(
        self,
        field_name: str,
        observations: list[SourceObservation],
        getter: Callable[[SourceObservation], list[str]],
        timestamp: datetime,
    ) -> tuple[list[str], ConsolidatedFact | None, list[EvidenceClaim]]:
        claims: list[EvidenceClaim] = []
        merged: list[str] = []
        seen: set[str] = set()
        contributors: list[SourceObservation] = []
        for observation in observations:
            values = getter(observation)
            if not values:
                continue
            contributors.append(observation)
            claims.append(self._claim(field_name, observation, values, timestamp))
            for value in values:
                normalized = normalize_text(value)
                if normalized not in seen:
                    seen.add(normalized)
                    merged.append(value)
        if not claims:
            return [], None, []

        best = max(contributors, key=self._observation_priority)
        confidence = self._fact_confidence(
            best, len({item.source_id for item in contributors}), False, timestamp
        )
        fact = ConsolidatedFact(
            field_name=field_name,
            value=merged,
            supporting_claim_ids=[claim.claim_id for claim in claims],
            confidence=confidence,
            resolution_rule_id="consolidation.union-list-values",
            resolution_rule_revision=self.rule_revision,
            consolidated_at=timestamp,
        )
        return merged, fact, claims

    def _claim(
        self,
        field_name: str,
        observation: SourceObservation,
        value: object,
        timestamp: datetime,
    ) -> EvidenceClaim:
        return EvidenceClaim(
            observation_id=observation.observation_id,
            source_id=observation.source_id,
            field_name=field_name,
            original_value=self._evidence_value(value),
            normalized_value=self._normalize_value(value),
            confidence=ConfidenceAssessment(
                level=observation.source_confidence,
                reasons=[f"Value observed directly from source {observation.source_id}."],
                rule_id="confidence.source-observation",
                rule_revision=1,
                assessed_at=timestamp,
            ),
        )

    def _fact_confidence(
        self,
        winner: SourceObservation,
        supporting_source_count: int,
        has_conflict: bool,
        timestamp: datetime,
    ) -> ConfidenceAssessment:
        level = winner.source_confidence
        reasons = [f"Selected evidence from {winner.source_id} by confidence and recency."]
        if supporting_source_count > 1 and not has_conflict:
            level = ConfidenceLevel.HIGH
            reasons.append("Independent observations agree on the normalized value.")
        if has_conflict:
            level = self._downgrade(level)
            reasons.append("A conflicting source value remains attached for review.")
        return ConfidenceAssessment(
            level=level,
            reasons=reasons,
            rule_id=self.rule_id,
            rule_revision=self.rule_revision,
            assessed_at=timestamp,
        )

    @staticmethod
    def _downgrade(level: ConfidenceLevel) -> ConfidenceLevel:
        return {
            ConfidenceLevel.HIGH: ConfidenceLevel.MEDIUM,
            ConfidenceLevel.MEDIUM: ConfidenceLevel.LOW,
            ConfidenceLevel.LOW: ConfidenceLevel.LOW,
            ConfidenceLevel.UNKNOWN: ConfidenceLevel.UNKNOWN,
        }[level]

    @staticmethod
    def _observation_priority(observation: SourceObservation) -> tuple[int, datetime]:
        return _CONFIDENCE_RANK[observation.source_confidence], observation.last_verified_at

    @staticmethod
    def _location_value(location: Location) -> str:
        return "|".join(
            part for part in (location.city, location.state_code, location.country_code) if part
        )

    @staticmethod
    def _winner_value(
        winners: dict[str, SourceObservation],
        field_name: str,
        fallback: WinnerT,
    ) -> WinnerT:
        winner = winners.get(field_name)
        return cast(WinnerT, getattr(winner, field_name)) if winner is not None else fallback

    @staticmethod
    def _evidence_value(value: object) -> EvidenceValue:
        if isinstance(value, StrEnum):
            return value.value
        if isinstance(value, Location):
            return JobConsolidator._location_value(value)
        if isinstance(value, list):
            return [str(item) for item in value]
        if value is None or isinstance(value, (str, int, float, bool)):
            return value
        return str(value)

    @staticmethod
    def _normalize_value(value: object) -> EvidenceValue:
        evidence_value = JobConsolidator._evidence_value(value)
        if isinstance(evidence_value, str):
            return normalize_text(evidence_value)
        if isinstance(evidence_value, list):
            return sorted(normalize_text(item) for item in evidence_value)
        return evidence_value
