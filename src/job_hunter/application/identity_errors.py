"""Stable error taxonomy for identity and web-session use cases."""


class IdentityError(Exception):
    """Base error for identity operations."""


class IdentityNotFoundError(IdentityError):
    """Requested identity or session does not exist."""


class IdentityAccessDeniedError(IdentityError):
    """Identity exists but is not allowed to authenticate."""


class IdentityConflictError(IdentityError):
    """Input conflicts with immutable identity state."""


class IdentityDuplicateError(IdentityConflictError):
    """An identity already belongs to another record."""


class IdentityConcurrencyError(IdentityConflictError):
    """A concurrent operation invalidated the attempted change."""


class IdentityReferenceError(IdentityConflictError):
    """Identity state references missing canonical data."""


class IdentityPersistenceError(IdentityError):
    """The identity operational store failed."""


class OidcAuthorizationError(IdentityError):
    """Base error for an OIDC authorization attempt."""


class InvalidOidcAuthorizationError(OidcAuthorizationError):
    """Authorization state is missing, expired, reused or inconsistent."""
