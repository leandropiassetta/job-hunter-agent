"""Stable errors for scheduler, worker, lease and cache operations."""


class OperationalError(RuntimeError):
    """Base application error for operational source processing."""


class OperationalConflictError(OperationalError):
    """Raised when an operational transition violates current state."""


class OperationalLeaseLostError(OperationalConflictError):
    """Raised when a worker no longer owns a live job lease."""


class OperationalPersistenceError(OperationalError):
    """Raised when the operational store fails."""
