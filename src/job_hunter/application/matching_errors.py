"""Stable application errors for transactional matching."""


class MatchingError(Exception):
    """Base error exposed by the Matching application boundary."""


class MatchingNotFoundError(MatchingError):
    """A required canonical input does not exist in the requested scope."""


class MatchingReferenceError(MatchingError):
    """A matching record references missing or foreign canonical state."""


class MatchingConflictError(MatchingError):
    """Stored matching state conflicts with the requested operation."""


class MatchingDuplicateError(MatchingError):
    """A matching identity already exists."""


class MatchingConcurrencyError(MatchingError):
    """A transient concurrent write prevented the operation."""


class MatchingPersistenceError(MatchingError):
    """The matching operational store failed."""
