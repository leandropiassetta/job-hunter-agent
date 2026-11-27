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


class ProfileSourceKind(StrEnum):
    LOCAL_FILE = "local_file"
    MANUAL_ENTRY = "manual_entry"
    MIGRATION = "migration"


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
    PREFERENCE = "preference"


class PriorityLevel(StrEnum):
    VERY_HIGH = "very_high"
    HIGH = "high"
    MEDIUM = "medium"
    LOW = "low"
    VERY_LOW = "very_low"


class SourceLifecycleStatus(StrEnum):
    DISCOVERED = "DISCOVERED"
    PROPOSED = "PROPOSED"
    UNDER_REVIEW = "UNDER_REVIEW"
    TECHNICALLY_VALIDATED = "TECHNICALLY_VALIDATED"
    APPROVED = "APPROVED"
    IMPLEMENTED = "IMPLEMENTED"
    ENABLED = "ENABLED"
    ACTIVE = "ACTIVE"
    DEGRADED = "DEGRADED"
    REJECTED = "REJECTED"
    PAUSED = "PAUSED"


class DiscoveryEvidenceType(StrEnum):
    OFFICIAL_API_DOCUMENTATION = "official_api_documentation"
    OFFICIAL_COMPANY_LINK = "official_company_link"
    PERMITTED_SEARCH_RESULT = "permitted_search_result"
    ATS_FINGERPRINT = "ats_fingerprint"
    MANUAL_SUGGESTION = "manual_suggestion"


class SourceAccessMethod(StrEnum):
    OFFICIAL_API = "official_api"
    PUBLIC_FEED = "public_feed"
    PUBLIC_PAGE = "public_page"
    GENERIC_CONNECTOR = "generic_connector"
    DEDICATED_CONNECTOR = "dedicated_connector"
    MANUAL_IMPORT = "manual_import"
    PERMITTED_SEARCH = "permitted_search"
    UNKNOWN = "unknown"


class DiscoveryDecisionType(StrEnum):
    MATCHED_KNOWN_SOURCE = "matched_known_source"
    CREATED_CANDIDATE = "created_candidate"
    UPDATED_CANDIDATE = "updated_candidate"
    DUPLICATE_EVIDENCE = "duplicate_evidence"
    CREATED_PROPOSAL = "created_proposal"
    UPDATED_PROPOSAL = "updated_proposal"
    RESUGGESTED_WITH_NEW_EVIDENCE = "resuggested_with_new_evidence"
    STRATEGY_FAILED = "strategy_failed"


class JobAvailability(StrEnum):
    OPEN = "open"
    CLOSED = "closed"
    UNKNOWN = "unknown"
    UNAVAILABLE = "unavailable"
    POSSIBLY_CLOSED = "possibly_closed"


class CatalogVisibility(StrEnum):
    PRIVATE = "private"
    SHARED = "shared"


class MatchAnalysisStatus(StrEnum):
    PENDING = "pending"
    COMPLETED = "completed"
    FAILED = "failed"
    STALE = "stale"
    ARCHIVED = "archived"


class MatchRecommendation(StrEnum):
    UNASSESSED = "unassessed"
    RECOMMENDED = "recommended"
    REVIEW_REQUIRED = "review_required"
    LOW_PRIORITY = "low_priority"
    NOT_RECOMMENDED = "not_recommended"


class OpportunityDecision(StrEnum):
    NEW = "new"
    SAVED = "saved"
    INTERESTED = "interested"
    IGNORED = "ignored"


class ApplicationStatus(StrEnum):
    PLANNED = "planned"
    QUEUED = "queued"
    WAITING_FOR_REVIEW = "waiting_for_review"
    WAITING_FOR_INFORMATION = "waiting_for_information"
    APPROVED = "approved"
    IN_PROGRESS = "in_progress"
    SUBMITTED = "submitted"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    RETRY_REQUIRED = "retry_required"
    BLOCKED = "blocked"
    WITHDRAWN = "withdrawn"


class HiringStage(StrEnum):
    UNKNOWN = "unknown"
    APPLIED = "applied"
    SCREENING = "screening"
    INTERVIEW = "interview"
    OFFER = "offer"
    REJECTED = "rejected"
    CLOSED = "closed"


class ApplicationMode(StrEnum):
    MANUAL = "manual"
    ASSISTED = "assisted"
    SEMI_AUTOMATIC = "semi_automatic"
    CONTROLLED_AUTOMATIC = "controlled_automatic"
