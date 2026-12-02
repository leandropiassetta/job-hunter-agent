"""Pure boundary tests from deterministic scoring to canonical matching."""

from datetime import datetime
from uuid import UUID, uuid4

import pytest

from job_hunter.application.matching import (
    ALGORITHM_VERSION,
    build_match_evaluation,
    build_scoring_policy_version,
)
from job_hunter.application.matching_projection import (
    project_candidate_profile,
    project_job_posting,
)
from job_hunter.config.models import BusinessRules
from job_hunter.domain.catalog import (
    CatalogScope,
    Opportunity,
    SourcePosting,
    SourcePostingContent,
    SourcePostingObservation,
)
from job_hunter.domain.enums import (
    ConfidenceLevel,
    EvidenceType,
    JobAvailability,
    MatchRecommendation,
    ProfileSourceKind,
    Recommendation,
    RuleCategory,
    Seniority,
    SourceAccessMethod,
)
from job_hunter.domain.models import ScoreEvaluation, ScoreReason
from job_hunter.domain.profile import (
    PreferenceContent,
    PreferenceVersion,
    ProfileSnapshot,
    ProfileSource,
    ResumeContent,
    ResumeSkill,
    ResumeVersion,
    TechnologyTarget,
    User,
)


def _profile_source(label: str) -> ProfileSource:
    return ProfileSource(
        kind=ProfileSourceKind.LOCAL_FILE,
        reference=label,
        content_sha256="a" * 64,
    )


def _snapshot(
    user_id: UUID,
    reference_time: datetime,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> ProfileSnapshot:
    resume = ResumeVersion(
        user_id=user_id,
        version_number=1,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("resume-fixture"),
        content=resume_content,
    )
    preferences = PreferenceVersion(
        user_id=user_id,
        version_number=1,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("preference-fixture"),
        content=preference_content,
    )
    user = User(
        user_id=user_id,
        display_name="Pessoa Ficticia",
        created_at=reference_time,
        updated_at=reference_time,
        revision=1,
        active_resume_version_id=resume.resume_version_id,
        active_preference_version_id=preferences.preference_version_id,
    )
    return ProfileSnapshot(user=user, resume=resume, preferences=preferences)


def _observation(
    posting_id: UUID,
    reference_time: datetime,
    *,
    payload_character: str,
    state_code: str | None = None,
) -> SourcePostingObservation:
    return SourcePostingObservation(
        source_posting_id=posting_id,
        observed_at=reference_time,
        source_reference=f"fixture-{posting_id}",
        payload_sha256=payload_character * 64,
        ingestion_method=SourceAccessMethod.MANUAL_IMPORT,
        adapter_version="manual-test-1",
        schema_version="1",
        content=SourcePostingContent(
            availability=JobAvailability.OPEN,
            title="Pessoa Desenvolvedora Ficticia",
            company="Empresa Ficticia",
            description="Descricao inteiramente ficticia.",
            state_code=state_code,
        ),
    )


def _score(rules: BusinessRules, reference_time: datetime) -> ScoreEvaluation:
    return ScoreEvaluation(
        rules_policy_id=rules.policy_id,
        rules_revision=rules.revision,
        evaluated_at=reference_time,
        direct_fit_score=80,
        transferability_score=75,
        location_score=100,
        freshness_score=90,
        priority_score=84,
        interview_potential_heuristic=84,
        reasons=[
            ScoreReason(
                rule_id="fictional.direct-fit",
                category=RuleCategory.DIRECT_FIT,
                impact=20,
                explanation="Regra inteiramente ficticia.",
                evidence=["Backend"],
            )
        ],
        direct_matches=["backend"],
        transferable_skills=["apis"],
        technical_gaps=["Tecnologia Ficticia"],
        risks=[],
        recommendation=Recommendation.HIGH_PRIORITY,
        recommended_despite_stack_difference=True,
    )


def test_build_match_evaluation_preserves_exact_canonical_inputs(
    reference_time: datetime,
    profile_user_id: UUID,
    rules: BusinessRules,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    resume = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("resume-fixture"),
        content=resume_content,
    )
    preferences = PreferenceVersion(
        user_id=profile_user_id,
        version_number=2,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("preference-fixture"),
        content=preference_content,
    )
    posting_ids = (uuid4(), uuid4())
    observations = (
        _observation(posting_ids[1], reference_time, payload_character="b"),
        _observation(posting_ids[0], reference_time, payload_character="c"),
    )
    opportunity = Opportunity(
        scope=CatalogScope.private(profile_user_id),
        source_posting_ids=posting_ids,
        created_at=reference_time,
        updated_at=reference_time,
        deduplication_confidence=ConfidenceLevel.UNKNOWN,
        deduplication_reasons=("Agrupamento ficticio para teste.",),
    )
    policy = build_scoring_policy_version(rules, created_at=reference_time)

    evaluation = build_match_evaluation(
        _score(rules, reference_time),
        evaluation_request_id=uuid4(),
        match_id=uuid4(),
        user_id=profile_user_id,
        opportunity=opportunity,
        resume=resume,
        preferences=preferences,
        observations=observations,
        scoring_policy=policy,
    )

    assert evaluation.opportunity_scope == CatalogScope.private(profile_user_id)
    assert evaluation.matching_input.resume_version_id == resume.resume_version_id
    assert evaluation.matching_input.preference_version_id == preferences.preference_version_id
    assert evaluation.matching_input.scoring_policy_version_id == (policy.scoring_policy_version_id)
    assert evaluation.matching_input.algorithm_version == ALGORITHM_VERSION
    assert len(evaluation.matching_input.evidence) == 2
    assert evaluation.recommendation is MatchRecommendation.RECOMMENDED
    assert evaluation.recommended_despite_stack_difference
    assert evaluation.transferable_skills == ("apis",)
    assert evaluation.score_reasons[0].rule_id == "fictional.direct-fit"


def test_build_match_evaluation_rejects_evidence_outside_opportunity(
    reference_time: datetime,
    profile_user_id: UUID,
    rules: BusinessRules,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    resume = ResumeVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("resume-fixture"),
        content=resume_content,
    )
    preferences = PreferenceVersion(
        user_id=profile_user_id,
        version_number=1,
        created_at=reference_time,
        created_by="fixture",
        source=_profile_source("preference-fixture"),
        content=preference_content,
    )
    opportunity = Opportunity(
        scope=CatalogScope.private(profile_user_id),
        source_posting_ids=(uuid4(),),
        created_at=reference_time,
        updated_at=reference_time,
        deduplication_confidence=ConfidenceLevel.UNKNOWN,
        deduplication_reasons=("Oportunidade ficticia.",),
    )

    with pytest.raises(ValueError, match="must belong to the evaluated opportunity"):
        build_match_evaluation(
            _score(rules, reference_time),
            evaluation_request_id=uuid4(),
            match_id=uuid4(),
            user_id=profile_user_id,
            opportunity=opportunity,
            resume=resume,
            preferences=preferences,
            observations=(_observation(uuid4(), reference_time, payload_character="d"),),
            scoring_policy=build_scoring_policy_version(
                rules,
                created_at=reference_time,
            ),
        )


def test_job_projection_preserves_state_code(
    reference_time: datetime,
    profile_user_id: UUID,
) -> None:
    scope = CatalogScope.private(profile_user_id)
    posting_id = uuid4()
    observation = _observation(posting_id, reference_time, payload_character="d", state_code="SC")
    posting = SourcePosting(
        source_posting_id=posting_id,
        scope=scope,
        source_id="manual-entry",
        original_id="fixture-state",
        first_discovered_at=reference_time,
        last_observed_at=reference_time,
        availability=JobAvailability.OPEN,
        current_observation_id=observation.observation_id,
    )
    opportunity = Opportunity(
        scope=scope,
        source_posting_ids=(posting_id,),
        created_at=reference_time,
        updated_at=reference_time,
        deduplication_reasons=("Oportunidade ficticia.",),
    )

    job = project_job_posting(opportunity, [posting], [observation])

    assert job.location.state_code == "SC"
    assert job.observations[0].location.state_code == "SC"


def test_candidate_projection_carries_work_mode_preferences(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    preferences = preference_content.model_copy(
        update={"hybrid_enabled": False, "onsite_enabled": False}
    )

    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume_content, preferences)
    )

    assert not candidate.preferences.hybrid_enabled
    assert not candidate.preferences.onsite_enabled


def test_candidate_projection_carries_seniority_and_technology_targets(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    preferences = preference_content.model_copy(
        update={"technology_targets": (TechnologyTarget(technology="Go"),)}
    )

    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume_content, preferences)
    )

    assert candidate.preferences.accepted_seniorities == [Seniority.JUNIOR, Seniority.MID]
    assert [target.technology for target in candidate.preferences.technology_targets] == ["Go"]


def test_candidate_projection_keeps_professional_experience_over_other_evidence(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    # The fixture lists "Tecnologia Ficticia" as study and in a professional experience.
    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume_content, preference_content)
    )

    evidence = {
        (item.skill, item.evidence_type, item.professionally_validated)
        for item in candidate.skill_evidence
    }
    assert evidence == {
        ("Tecnologia Ficticia", EvidenceType.STUDY, False),
        ("Tecnologia Ficticia", EvidenceType.PROFESSIONAL, True),
    }
    assert candidate.validated_skill_names(professional_only=True) == {"tecnologia ficticia"}


def test_candidate_projection_does_not_repeat_professional_evidence(
    reference_time: datetime,
    profile_user_id: UUID,
    resume_content: ResumeContent,
    preference_content: PreferenceContent,
) -> None:
    resume = resume_content.model_copy(
        update={
            "skills": (
                ResumeSkill(
                    skill="TECNOLOGIA FICTICIA",
                    evidence_type=EvidenceType.PROFESSIONAL,
                    professionally_validated=True,
                ),
            )
        }
    )

    candidate = project_candidate_profile(
        _snapshot(profile_user_id, reference_time, resume, preference_content)
    )

    assert [item.skill for item in candidate.skill_evidence] == ["TECNOLOGIA FICTICIA"]
