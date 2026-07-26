"""Stable application errors for the Profile context."""


class ProfileError(Exception):
    """Base error for versioned profile operations."""


class ProfileNotFoundError(ProfileError, LookupError):
    """Raised when a requested user or profile version does not exist."""


class IncompleteProfileError(ProfileError):
    """Raised when a user has no complete active profile."""


class ProfileConflictError(ProfileError):
    """Raised when an operation conflicts with existing profile state."""


class ProfileDuplicateError(ProfileConflictError):
    """Raised when an identifier or version number is already in use."""


class ProfileConcurrencyError(ProfileConflictError):
    """Raised when optimistic revision or sequential version checks fail."""


class ProfileReferenceError(ProfileConflictError):
    """Raised when a profile record references missing or foreign state."""


class ProfileImportConflictError(ProfileConflictError):
    """Raised when imported provenance conflicts with structured content."""


class ProfilePersistenceError(ProfileError):
    """Raised when the operational store fails outside a known conflict."""
