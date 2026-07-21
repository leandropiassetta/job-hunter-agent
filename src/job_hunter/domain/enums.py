"""Stable enumerations used by the deterministic core."""

from enum import StrEnum


class WorkMode(StrEnum):
    REMOTE = "remote"
    HYBRID = "hybrid"
    ONSITE = "onsite"
    UNKNOWN = "unknown"


class ContractType(StrEnum):
    CLT = "clt"
    PJ = "pj"
    CONTRACT = "contract"
    FULL_TIME = "full_time"
    PART_TIME = "part_time"
    INTERNSHIP = "internship"
    TEMPORARY = "temporary"
    UNKNOWN = "unknown"


class Seniority(StrEnum):
    JUNIOR = "junior"
    MID = "mid"
    SENIOR = "senior"
    SPECIALIST = "specialist"
    TECH_LEAD = "tech_lead"
    UNKNOWN = "unknown"


class JobStatus(StrEnum):
    NEW = "new"
    EVALUATED = "evaluated"
    APPLICATION_PLANNED = "application_planned"
    APPLIED = "applied"
    IGNORED = "ignored"
    DUPLICATE = "duplicate"
    EXPIRED = "expired"


class EvidenceType(StrEnum):
    PROFESSIONAL = "professional"
    PROJECT = "project"
    EDUCATION = "education"
    STUDY = "study"
    VALIDATED_STATEMENT = "validated_statement"


class ConfidenceLevel(StrEnum):
    HIGH = "HIGH"
    MEDIUM = "MEDIUM"
    LOW = "LOW"
    UNKNOWN = "UNKNOWN"


class SalaryReferenceType(StrEnum):
    CANDIDATE_EXPECTATION = "CANDIDATE_EXPECTATION"
    MARKET_ESTIMATE = "MARKET_ESTIMATE"
    JOB_ADVERTISED = "JOB_ADVERTISED"


class SalaryPeriod(StrEnum):
    HOURLY = "hourly"
    MONTHLY = "monthly"
    YEARLY = "yearly"
    UNKNOWN = "unknown"


class ValueBasis(StrEnum):
    GROSS = "gross"
    NET = "net"
    UNKNOWN = "unknown"


class Recommendation(StrEnum):
    HIGH_PRIORITY = "high_priority"
    APPLY = "apply"
    REVIEW = "review"
    LOW_PRIORITY = "low_priority"
    CLOSED = "closed"


class RuleCategory(StrEnum):
    DIRECT_FIT = "direct_fit"
    TRANSFERABILITY = "transferability"
    LOCATION = "location"
    FRESHNESS = "freshness"
    LANGUAGE = "language"
    GAP = "gap"
    RISK = "risk"
    AVAILABILITY = "availability"


class PriorityLevel(StrEnum):
    VERY_HIGH = "very_high"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"
