"""Render one auditable CSV row per consolidated job."""

import csv
from collections.abc import Iterable
from io import StringIO

from job_hunter.domain.models import JobPosting

CSV_FIELDS = [
    "job_id",
    "title",
    "company",
    "location",
    "work_mode",
    "seniority",
    "status",
    "published_at",
    "priority_score",
    "direct_fit_score",
    "transferability_score",
    "location_score",
    "freshness_score",
    "interview_potential_heuristic",
    "recommendation",
    "recommended_despite_stack_difference",
    "human_review_required",
    "source_ids",
    "source_urls",
    "direct_matches",
    "transferable_skills",
    "technical_gaps",
    "risks",
    "review_reasons",
    "score_reasons",
    "conflicting_fields",
    "first_collected_at",
    "last_verified_at",
]


def render_csv_report(jobs: list[JobPosting]) -> str:
    output = StringIO(newline="")
    writer = csv.DictWriter(output, fieldnames=CSV_FIELDS, lineterminator="\n")
    writer.writeheader()
    for job in jobs:
        if job.score is None:
            raise ValueError(f"job {job.job_id} has not been scored")
        score = job.score
        conflicts = [
            name for name, fact in job.consolidated_facts.items() if fact.conflicting_claim_ids
        ]
        writer.writerow(
            {
                "job_id": str(job.job_id),
                "title": job.title,
                "company": job.company,
                "location": f"{job.location.city}/{job.location.state_code or ''}",
                "work_mode": job.work_mode.value,
                "seniority": job.seniority.value,
                "status": job.status.value,
                "published_at": job.published_at.isoformat() if job.published_at else "",
                "priority_score": score.priority_score,
                "direct_fit_score": score.direct_fit_score,
                "transferability_score": score.transferability_score,
                "location_score": score.location_score,
                "freshness_score": score.freshness_score,
                "interview_potential_heuristic": score.interview_potential_heuristic,
                "recommendation": score.recommendation.value,
                "recommended_despite_stack_difference": (
                    score.recommended_despite_stack_difference
                ),
                "human_review_required": score.human_review_required,
                "source_ids": _join(item.source_id for item in job.observations),
                "source_urls": _join(str(item.original_url) for item in job.observations),
                "direct_matches": _join(score.direct_matches),
                "transferable_skills": _join(score.transferable_skills),
                "technical_gaps": _join(score.technical_gaps),
                "risks": _join(score.risks),
                "review_reasons": _join(score.review_reasons),
                "score_reasons": _join(
                    f"{item.rule_id}:{item.impact:+.2f}:{item.explanation}"
                    for item in score.reasons
                ),
                "conflicting_fields": _join(conflicts),
                "first_collected_at": job.first_collected_at.isoformat(),
                "last_verified_at": job.last_verified_at.isoformat(),
            }
        )
    return output.getvalue()


def _join(values: Iterable[str]) -> str:
    return " | ".join(values)
