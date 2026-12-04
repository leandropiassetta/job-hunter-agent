"""Configurable deterministic scoring with an auditable reason trail."""

from __future__ import annotations

from datetime import datetime

from job_hunter.config.models import (
    BusinessRules,
    FreshnessBand,
    SignalRule,
)
from job_hunter.domain.enums import (
    EvidenceType,
    JobStatus,
    Recommendation,
    RuleCategory,
)
from job_hunter.domain.models import (
    CandidateProfileVersion,
    JobPosting,
    ScoreEvaluation,
    ScoreReason,
    utc_now,
)
from job_hunter.scoring.job_requirements import (
    has_job_fundamental,
    requests_advanced_english,
    requires_relocation,
    technology_evidence,
)
from job_hunter.scoring.location import assess_location
from job_hunter.scoring.normalization import canonical_technology, normalize_text
from job_hunter.scoring.preferences import assess_preferences
from job_hunter.scoring.signals import signal_matches


class DeterministicScorer:
    """Evaluate direct fit, transferability, location, and urgency without an LLM."""

    def evaluate_job(
        self,
        job: JobPosting,
        candidate: CandidateProfileVersion,
        rules: BusinessRules,
        *,
        evaluated_at: datetime | None = None,
    ) -> JobPosting:
        evaluation = self.score(job, candidate, rules, evaluated_at=evaluated_at)
        status = JobStatus.EXPIRED if job.is_open is False else JobStatus.EVALUATED
        return job.model_copy(
            update={
                "score": evaluation,
                "status": status,
                "human_review_required": (
                    job.human_review_required or evaluation.human_review_required
                ),
            }
        )

    def score(
        self,
        job: JobPosting,
        candidate: CandidateProfileVersion,
        rules: BusinessRules,
        *,
        evaluated_at: datetime | None = None,
    ) -> ScoreEvaluation:
        timestamp = evaluated_at or utc_now()
        reasons: list[ScoreReason] = []
        direct_matches: list[str] = []
        transferable_skills: list[str] = []
        technical_gaps: list[str] = []
        risks: list[str] = []
        review_reasons: list[str] = []

        job_text = self._job_text(job)
        candidate_text = self._candidate_text(candidate)

        exclusions = rules.scoring.case_sensitive_exclusions
        matched_roles = [
            signal
            for signal in rules.scoring.role_signals
            if signal_matches(
                signal, title=job.title, text=job_text, case_sensitive_exclusions=exclusions
            )
        ]
        primary_role = max(matched_roles, key=lambda item: item.points, default=None)
        direct_score = primary_role.points if primary_role else 0.0
        if primary_role:
            direct_matches.extend(signal.id for signal in matched_roles)
            reasons.append(
                ScoreReason(
                    rule_id=f"direct.role.{primary_role.id}",
                    category=RuleCategory.DIRECT_FIT,
                    impact=primary_role.points,
                    explanation=f"The job matches the configured role signal '{primary_role.id}'.",
                    evidence=[job.title],
                )
            )
        else:
            reasons.append(
                ScoreReason(
                    rule_id="direct.role.no-match",
                    category=RuleCategory.GAP,
                    impact=0,
                    explanation="No configured target role signal was found.",
                    evidence=[job.title],
                )
            )

        aliases = rules.scoring.technology.aliases
        case_sensitive_aliases = rules.scoring.technology.case_sensitive_aliases
        # ADR-0026: evidence is grouped by canonical technology before deciding
        # fit; one professionally validated evidence makes the technology
        # professional, and only professional technologies are direct matches.
        evidence_origins: dict[str, set[EvidenceType]] = {}
        professional_technologies: set[str] = set()
        for evidence in candidate.skill_evidence:
            technology = canonical_technology(evidence.skill, aliases, case_sensitive_aliases)
            evidence_origins.setdefault(technology, set()).add(evidence.evidence_type)
            if evidence.professionally_validated:
                professional_technologies.add(technology)
        technologies = technology_evidence(job, rules.scoring.technology, exclusions)
        job_technologies = technologies.mentioned
        direct_technologies = sorted(job_technologies & professional_technologies)
        if direct_technologies:
            technology_points = min(
                rules.scoring.technology.maximum_direct_technology_points,
                rules.scoring.technology.direct_match_base_points
                + rules.scoring.technology.additional_match_points * (len(direct_technologies) - 1),
            )
            direct_score += technology_points
            direct_matches.extend(f"technology:{item}" for item in direct_technologies)
            reasons.append(
                ScoreReason(
                    rule_id="direct.technology.matches",
                    category=RuleCategory.DIRECT_FIT,
                    impact=technology_points,
                    explanation=(
                        "Technologies with validated professional evidence match the job."
                    ),
                    evidence=direct_technologies,
                )
            )
        non_professional = [
            f"{technology} ({_origins(evidence_origins[technology])})"
            for technology in sorted(
                (job_technologies & set(evidence_origins)) - professional_technologies
            )
        ]
        non_professional_points = 0.0
        if non_professional:
            non_professional_points = min(
                rules.scoring.technology.maximum_non_professional_points,
                rules.scoring.technology.non_professional_match_points * len(non_professional),
            )
            transferable_skills.extend(f"technology:{item}" for item in non_professional)
            reasons.append(
                ScoreReason(
                    rule_id="transferability.technology.non-professional",
                    category=RuleCategory.TRANSFERABILITY,
                    impact=non_professional_points,
                    explanation=(
                        "Job technologies match candidate evidence that is not professionally "
                        "validated; they count as transferable, not as direct fit."
                    ),
                    evidence=non_professional,
                )
            )

        primary_technology = (
            canonical_technology(job.primary_technology, aliases, case_sensitive_aliases)
            if job.primary_technology
            else None
        )
        different_primary_stack = bool(
            primary_technology and primary_technology not in professional_technologies
        )
        missing_required = technologies.required - professional_technologies
        inferred_stack_difference = bool(
            primary_technology is None
            and technologies.stack_hints
            and not technologies.stack_hints.intersection(professional_technologies)
        )
        different_stack = different_primary_stack or inferred_stack_difference
        if different_primary_stack:
            direct_score += rules.scoring.stack_rules.unproven_primary_language_adjustment
            gap = (
                f"No validated professional evidence for primary technology: "
                f"{job.primary_technology}."
            )
            technical_gaps.append(gap)
            reasons.append(
                ScoreReason(
                    rule_id="gap.primary-technology-unproven",
                    category=RuleCategory.GAP,
                    impact=rules.scoring.stack_rules.unproven_primary_language_adjustment,
                    explanation=(
                        "The primary technology is not professionally validated; the configured "
                        "penalty is non-eliminatory."
                    ),
                    evidence=[job.primary_technology or "unknown"],
                )
            )
        missing_other_requirements = sorted(missing_required - {primary_technology})
        if missing_other_requirements:
            technical_gaps.extend(
                f"No validated professional evidence for required technology: {technology}."
                for technology in missing_other_requirements
            )
            reasons.append(
                ScoreReason(
                    rule_id="gap.required-technology-unproven",
                    category=RuleCategory.GAP,
                    impact=0,
                    explanation=(
                        "The vacancy requires technologies without validated professional evidence."
                    ),
                    evidence=missing_other_requirements,
                )
            )
        elif inferred_stack_difference:
            technical_gaps.extend(
                f"No validated professional evidence for detected technology: {technology}."
                for technology in sorted(technologies.stack_hints)
            )
            reasons.append(
                ScoreReason(
                    rule_id="gap.detected-stack-unproven",
                    category=RuleCategory.GAP,
                    impact=0,
                    explanation=(
                        "Detected job technologies have no validated professional match; "
                        "this does not exclude the job."
                    ),
                    evidence=sorted(technologies.stack_hints),
                )
            )

        job_fundamentals: list[SignalRule] = []
        matched_fundamentals: list[SignalRule] = []
        for signal in rules.scoring.fundamental_signals:
            if has_job_fundamental(signal, job, exclusions):
                job_fundamentals.append(signal)
                if signal_matches(
                    signal,
                    title=candidate_text,
                    text=candidate_text,
                    case_sensitive_exclusions=exclusions,
                ):
                    matched_fundamentals.append(signal)

        transfer_score = non_professional_points + sum(
            signal.points for signal in matched_fundamentals
        )
        if different_stack and primary_role:
            transfer_score += rules.scoring.technology.different_stack_transferability_base
            reasons.append(
                ScoreReason(
                    rule_id="transferability.different-stack-base",
                    category=RuleCategory.TRANSFERABILITY,
                    impact=rules.scoring.technology.different_stack_transferability_base,
                    explanation=(
                        "A target engineering role remains transferable despite a different "
                        "primary stack."
                    ),
                    evidence=[primary_role.id],
                )
            )

        for signal in matched_fundamentals:
            transferable_skills.append(signal.id)
            reasons.append(
                ScoreReason(
                    rule_id=f"transferability.fundamental.{signal.id}",
                    category=RuleCategory.TRANSFERABILITY,
                    impact=signal.points,
                    explanation=f"Transferable engineering fundamental matched: {signal.id}.",
                    evidence=signal.terms,
                )
            )

        final_adjustment = 0.0
        if job_fundamentals and not matched_fundamentals:
            adjustment = (
                rules.scoring.risk_rules.missing_required_engineering_fundamentals_adjustment
            )
            final_adjustment += adjustment
            risk = (
                "No validated evidence matched the engineering fundamentals identified in the job."
            )
            risks.append(risk)
            technical_gaps.extend(f"Missing fundamental: {item.id}." for item in job_fundamentals)
            reasons.append(
                ScoreReason(
                    rule_id="risk.no-required-fundamentals",
                    category=RuleCategory.RISK,
                    impact=adjustment,
                    explanation=risk,
                    evidence=[item.id for item in job_fundamentals],
                )
            )

        location = assess_location(job, candidate, rules)
        location_score = location.score
        reasons.extend(location.reasons)
        review_reasons.extend(location.review_reasons)
        risks.extend(location.risks)

        freshness_score, freshness_reason, freshness_review = self._freshness_score(
            job, rules, timestamp
        )
        reasons.append(freshness_reason)
        if freshness_review:
            review_reasons.append(freshness_review)

        language_adjustment = self._language_adjustment(job, candidate, rules, reasons)
        final_adjustment += language_adjustment

        preferences = assess_preferences(
            job, candidate, rules, job_technologies=frozenset(job_technologies)
        )
        final_adjustment += preferences.adjustment
        reasons.extend(preferences.reasons)
        risks.extend(preferences.risks)

        if requests_advanced_english(job, rules.scoring.risk_rules.mandatory_english_terms):
            english_level = normalize_text(candidate.language_proficiency.get("english", "unknown"))
            if english_level in {"", "unknown", "desconhecido"}:
                adjustment = rules.scoring.risk_rules.unknown_mandatory_english_adjustment
                final_adjustment += adjustment
                risk = "Advanced English is required, but the validated candidate level is unknown."
                risks.append(risk)
                reasons.append(
                    ScoreReason(
                        rule_id="risk.mandatory-english-unknown",
                        category=RuleCategory.RISK,
                        impact=adjustment,
                        explanation=risk,
                        evidence=["candidate.english=unknown"],
                    )
                )
                if rules.scoring.risk_rules.unknown_mandatory_english_requires_review:
                    review_reasons.append(risk)

        risk_rules = rules.scoring.risk_rules
        if job.relocation_required is True or requires_relocation(
            job, risk_rules.mandatory_relocation_terms, risk_rules.relocation_negation_terms
        ):
            adjustment = rules.scoring.risk_rules.mandatory_relocation_adjustment
            final_adjustment += adjustment
            risk = "The job explicitly requires relocation."
            risks.append(risk)
            review_reasons.append(risk)
            reasons.append(
                ScoreReason(
                    rule_id="risk.mandatory-relocation",
                    category=RuleCategory.RISK,
                    impact=adjustment,
                    explanation=risk,
                    evidence=[job.location.city or "unknown"],
                )
            )

        if job.human_review_required:
            conflict_reason = "Critical source fields conflict and require human review."
            risks.append(conflict_reason)
            review_reasons.append(conflict_reason)
        if job.consolidation_conflicts:
            explanation = (
                "Sources report divergent values for "
                + ", ".join(job.consolidation_conflicts)
                + "; the fields stay unknown until a human review."
            )
            review_reasons.append(explanation)
            reasons.append(
                ScoreReason(
                    rule_id="review.source-conflict",
                    category=RuleCategory.RISK,
                    impact=0,
                    explanation=explanation,
                    evidence=list(job.consolidation_conflicts),
                )
            )

        if job.is_open is None:
            review_reasons.append("The job availability has not been confirmed.")
        if job.is_open is False:
            reasons.append(
                ScoreReason(
                    rule_id="availability.closed",
                    category=RuleCategory.AVAILABILITY,
                    impact=-100,
                    explanation="The source confirms that the job no longer accepts applications.",
                    evidence=[
                        str(item.original_url)
                        for item in job.observations
                        if item.original_url is not None
                    ],
                )
            )

        direct_score = self._clamp(direct_score, rules)
        transfer_score = self._clamp(transfer_score, rules)
        weights = rules.scoring.dimension_weights
        priority_score = (
            direct_score * weights.direct_fit
            + transfer_score * weights.transferability
            + location_score * weights.location_and_work_mode
            + freshness_score * weights.freshness
        ) / 100
        priority_score = self._clamp(priority_score + final_adjustment, rules)
        active = job.is_open is not False
        if not active:
            priority_score = 0.0

        human_review = bool(review_reasons)
        recommendation = self._recommendation(priority_score, active, human_review, rules)
        recommended_different_stack = bool(
            (different_stack or (primary_technology is None and missing_required))
            and primary_role
            and len(matched_fundamentals) >= 2
            and active
            and priority_score >= rules.scoring.thresholds.review
        )

        return ScoreEvaluation(
            rules_policy_id=rules.policy_id,
            rules_revision=rules.revision,
            evaluated_at=timestamp,
            direct_fit_score=round(direct_score, 2),
            transferability_score=round(transfer_score, 2),
            location_score=round(location_score, 2),
            freshness_score=round(freshness_score, 2),
            priority_score=round(priority_score, 2),
            # ADR-0026: no independent interview model exists; never a copy of the score.
            interview_potential_heuristic=None,
            reasons=reasons,
            direct_matches=sorted(set(direct_matches)),
            transferable_skills=sorted(set(transferable_skills)),
            technical_gaps=sorted(set(technical_gaps)),
            risks=sorted(set(risks)),
            recommendation=recommendation,
            active_for_application=active,
            human_review_required=human_review,
            review_reasons=sorted(set(review_reasons)),
            recommended_despite_stack_difference=recommended_different_stack,
        )

    def freshness_rule_id(
        self,
        job: JobPosting,
        rules: BusinessRules,
        *,
        evaluated_at: datetime,
    ) -> str:
        """Return the exact freshness rule that would be used by scoring."""

        _, reason, _ = self._freshness_score(job, rules, evaluated_at)
        return reason.rule_id

    @staticmethod
    def _job_text(job: JobPosting) -> str:
        return " ".join(
            [
                job.title,
                job.description,
                *job.requirements,
                *job.technologies,
                job.primary_technology or "",
            ]
        )

    @staticmethod
    def _candidate_text(candidate: CandidateProfileVersion) -> str:
        return " ".join(
            [
                *(item.skill for item in candidate.skill_evidence),
                candidate.evidence_text or "",
            ]
        )

    def _freshness_score(
        self,
        job: JobPosting,
        rules: BusinessRules,
        evaluated_at: datetime,
    ) -> tuple[float, ScoreReason, str | None]:
        if job.is_open is False:
            return (
                0.0,
                ScoreReason(
                    rule_id="freshness.closed",
                    category=RuleCategory.FRESHNESS,
                    impact=0,
                    explanation="Closed jobs have no application urgency.",
                    evidence=[],
                ),
                None,
            )
        if job.published_at is None:
            unknown = rules.freshness_unknown
            message = (
                "Publication date is unknown and requires review."
                if unknown.requires_review
                else "Publication date is unknown; urgency is neutral."
            )
            return (
                unknown.score,
                ScoreReason(
                    rule_id="freshness.unknown",
                    category=RuleCategory.FRESHNESS,
                    impact=unknown.score,
                    explanation=message,
                    evidence=[],
                ),
                message if unknown.requires_review else None,
            )

        age_days = max(0, (evaluated_at.date() - job.published_at.date()).days)
        band = self._freshness_band(age_days, rules.freshness_bands)
        maximum_adjustment = max(item.score_adjustment for item in rules.freshness_bands)
        score = 0.0 if maximum_adjustment == 0 else band.score_adjustment / maximum_adjustment * 100
        reason = ScoreReason(
            rule_id=f"freshness.{band.id}",
            category=RuleCategory.FRESHNESS,
            impact=score,
            explanation=(
                f"The job is {age_days} day(s) old and has '{band.priority.value}' urgency."
            ),
            evidence=[job.published_at.isoformat()],
        )
        return score, reason, None

    @staticmethod
    def _freshness_band(age_days: int, bands: list[FreshnessBand]) -> FreshnessBand:
        for band in bands:
            if age_days >= band.minimum_days and (
                band.maximum_days is None or age_days <= band.maximum_days
            ):
                return band
        raise ValueError(f"no freshness band configured for age {age_days}")

    @staticmethod
    def _language_adjustment(
        job: JobPosting,
        candidate: CandidateProfileVersion,
        rules: BusinessRules,
        reasons: list[ScoreReason],
    ) -> float:
        language = normalize_text(job.job_language or "")
        preferred = {
            normalize_text(item)
            for item in [
                *candidate.preferences.preferred_job_languages,
                *rules.job_language.preferred,
            ]
        }
        if not language:
            adjustment = rules.job_language.unknown_language_priority_bonus
            rule_id = "language.unknown"
            explanation = "The publication language is unknown; the job remains eligible."
        elif language in preferred:
            adjustment = rules.job_language.preferred_priority_bonus
            rule_id = "language.preferred"
            explanation = "The publication language matches a configured preference."
        else:
            adjustment = rules.job_language.other_language_priority_bonus
            rule_id = "language.other-eligible"
            explanation = "A different publication language remains eligible by configuration."
        reasons.append(
            ScoreReason(
                rule_id=rule_id,
                category=RuleCategory.LANGUAGE,
                impact=adjustment,
                explanation=explanation,
                evidence=[job.job_language or "unknown"],
            )
        )
        return adjustment

    @staticmethod
    def _clamp(value: float, rules: BusinessRules) -> float:
        return max(rules.scoring.minimum_score, min(rules.scoring.maximum_score, value))

    @staticmethod
    def _recommendation(
        score: float,
        active: bool,
        human_review: bool,
        rules: BusinessRules,
    ) -> Recommendation:
        if not active:
            return Recommendation.CLOSED
        if human_review and score >= rules.scoring.thresholds.review:
            return Recommendation.REVIEW
        if score >= rules.scoring.thresholds.high_priority:
            return Recommendation.HIGH_PRIORITY
        if score >= rules.scoring.thresholds.apply:
            return Recommendation.APPLY
        if score >= rules.scoring.thresholds.review:
            return Recommendation.REVIEW
        return Recommendation.LOW_PRIORITY


def _origins(types: set[EvidenceType]) -> str:
    return ", ".join(item.value for item in EvidenceType if item in types)
