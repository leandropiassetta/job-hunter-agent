"""Domain models and invariants."""

from job_hunter.domain.enums import (
    ConfidenceLevel,
    ContractType,
    EvidenceType,
    JobStatus,
    Recommendation,
    SalaryPeriod,
    SalaryReferenceType,
    Seniority,
    WorkMode,
)
from job_hunter.domain.models import (
    CandidateProfileVersion,
    CollectionBatch,
    ConfidenceAssessment,
    ConsolidatedFact,
    EvidenceClaim,
    JobPosting,
    ScoreEvaluation,
    SourceObservation,
)

__all__ = [
    "CandidateProfileVersion",
    "CollectionBatch",
    "ConfidenceAssessment",
    "ConfidenceLevel",
    "ConsolidatedFact",
    "ContractType",
    "EvidenceClaim",
    "EvidenceType",
    "JobPosting",
    "JobStatus",
    "Recommendation",
    "SalaryPeriod",
    "SalaryReferenceType",
    "ScoreEvaluation",
    "Seniority",
    "SourceObservation",
    "WorkMode",
]
