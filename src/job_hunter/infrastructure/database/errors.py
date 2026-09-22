"""Translate SQLAlchemy failures into the stable Profile error contract."""

from typing import NoReturn

from sqlalchemy.exc import IntegrityError, OperationalError, SQLAlchemyError

from job_hunter.application.catalog_errors import (
    CatalogConcurrencyError,
    CatalogConflictError,
    CatalogDuplicateError,
    CatalogPersistenceError,
    CatalogReferenceError,
)
from job_hunter.application.identity_errors import (
    IdentityConcurrencyError,
    IdentityConflictError,
    IdentityDuplicateError,
    IdentityPersistenceError,
    IdentityReferenceError,
)
from job_hunter.application.matching_errors import (
    MatchingConcurrencyError,
    MatchingConflictError,
    MatchingDuplicateError,
    MatchingPersistenceError,
    MatchingReferenceError,
)
from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConcurrencyError,
    OpportunityInteractionConflictError,
    OpportunityInteractionDuplicateError,
    OpportunityInteractionPersistenceError,
    OpportunityInteractionReferenceError,
)
from job_hunter.application.profile_errors import (
    ProfileConcurrencyError,
    ProfileConflictError,
    ProfileDuplicateError,
    ProfilePersistenceError,
    ProfileReferenceError,
)

_CONCURRENCY_CONSTRAINTS = {
    "uq_profile_preference_user_version",
    "uq_profile_resume_user_version",
}
_DUPLICATE_CONSTRAINTS = {
    "pk_profile_preference_versions",
    "pk_profile_resume_versions",
    "pk_profile_users",
}
_REFERENCE_CONSTRAINT_PREFIXES = ("fk_profile_",)
_TRANSIENT_SQLSTATES = {
    "40001",  # serialization_failure
    "40P01",  # deadlock_detected
    "55P03",  # lock_not_available
}


def _constraint_name(error: IntegrityError) -> str | None:
    diagnostic = getattr(error.orig, "diag", None)
    value = getattr(diagnostic, "constraint_name", None)
    return str(value) if value is not None else None


def raise_profile_store_error(error: SQLAlchemyError) -> NoReturn:
    if isinstance(error, IntegrityError):
        constraint = _constraint_name(error)
        if constraint in _CONCURRENCY_CONSTRAINTS:
            raise ProfileConcurrencyError(
                "another transaction allocated the same profile version number"
            ) from error
        if constraint in _DUPLICATE_CONSTRAINTS:
            raise ProfileDuplicateError("profile identifier already exists") from error
        if constraint is not None and constraint.startswith(_REFERENCE_CONSTRAINT_PREFIXES):
            raise ProfileReferenceError(
                "profile record references missing or foreign state"
            ) from error
        raise ProfileConflictError("profile data violates a persistence invariant") from error

    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in _TRANSIENT_SQLSTATES:
            raise ProfileConcurrencyError(
                "profile transaction failed because of a transient concurrency conflict"
            ) from error

    raise ProfilePersistenceError("profile operational store failed") from error


def raise_identity_store_error(error: SQLAlchemyError) -> NoReturn:
    if isinstance(error, IntegrityError):
        constraint = _constraint_name(error)
        if constraint in {
            "pk_identity_external_bindings",
            "pk_identity_web_sessions",
            "pk_identity_oidc_authorization_attempts",
            "uq_identity_external_issuer_subject",
            "uq_identity_oidc_attempt_state_hash",
            "uq_identity_web_session_token_hash",
        }:
            raise IdentityDuplicateError("identity or session already exists") from error
        if constraint is not None and constraint.startswith("fk_identity_"):
            raise IdentityReferenceError(
                "identity record references missing or foreign state"
            ) from error
        raise IdentityConflictError("identity data violates a persistence invariant") from error

    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in _TRANSIENT_SQLSTATES:
            raise IdentityConcurrencyError(
                "identity transaction failed because of a transient conflict"
            ) from error

    raise IdentityPersistenceError("identity operational store failed") from error


def raise_catalog_store_error(error: SQLAlchemyError) -> NoReturn:
    if isinstance(error, IntegrityError):
        constraint = _constraint_name(error)
        if constraint in {
            "pk_catalog_opportunities",
            "pk_catalog_opportunity_postings",
            "pk_catalog_source_posting_observations",
            "pk_catalog_source_postings",
            "uq_catalog_membership_posting",
            "uq_catalog_posting_scoped_identity",
        }:
            raise CatalogDuplicateError("catalog identity already exists") from error
        if constraint is not None and constraint.startswith("fk_catalog_"):
            raise CatalogReferenceError(
                "catalog record references missing or foreign state"
            ) from error
        raise CatalogConflictError("catalog data violates a persistence invariant") from error

    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in _TRANSIENT_SQLSTATES:
            raise CatalogConcurrencyError(
                "catalog transaction failed because of a transient concurrency conflict"
            ) from error

    raise CatalogPersistenceError("catalog operational store failed") from error


def raise_matching_store_error(error: SQLAlchemyError) -> NoReturn:
    if isinstance(error, IntegrityError):
        constraint = _constraint_name(error)
        if constraint in {
            "pk_matching_evaluation_evidence",
            "pk_matching_evaluations",
            "pk_matching_scoring_policy_versions",
            "pk_matching_user_job_matches",
            "uq_matching_evaluation_request",
            "uq_matching_policy_revision",
            "uq_matching_user_opportunity",
        }:
            raise MatchingDuplicateError("matching identity already exists") from error
        if constraint is not None and constraint.startswith("fk_matching_"):
            raise MatchingReferenceError(
                "matching record references missing or foreign state"
            ) from error
        raise MatchingConflictError("matching data violates a persistence invariant") from error

    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in _TRANSIENT_SQLSTATES:
            raise MatchingConcurrencyError(
                "matching transaction failed because of a transient concurrency conflict"
            ) from error

    raise MatchingPersistenceError("matching operational store failed") from error


def raise_opportunity_interaction_store_error(error: SQLAlchemyError) -> NoReturn:
    if isinstance(error, IntegrityError):
        constraint = _constraint_name(error)
        if constraint in {
            "pk_manual_applications",
            "pk_user_opportunity_state_changes",
            "pk_user_opportunity_states",
            "uq_manual_application_channel",
            "uq_manual_application_request",
            "uq_user_opportunity_change_request",
            "uq_user_opportunity_state_identity",
        }:
            raise OpportunityInteractionDuplicateError(
                "opportunity interaction identity already exists"
            ) from error
        if constraint is not None and (
            constraint.startswith("fk_manual_application_")
            or constraint.startswith("fk_user_opportunity_")
        ):
            raise OpportunityInteractionReferenceError(
                "opportunity interaction references missing or foreign state"
            ) from error
        raise OpportunityInteractionConflictError(
            "opportunity interaction violates a persistence invariant"
        ) from error

    if isinstance(error, OperationalError):
        sqlstate = getattr(error.orig, "sqlstate", None)
        if sqlstate in _TRANSIENT_SQLSTATES:
            raise OpportunityInteractionConcurrencyError(
                "opportunity interaction failed because of a transient conflict"
            ) from error

    raise OpportunityInteractionPersistenceError(
        "opportunity interaction operational store failed"
    ) from error
