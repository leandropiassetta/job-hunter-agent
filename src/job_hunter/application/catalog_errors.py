"""Stable error contract for canonical catalog operations."""


class CatalogError(RuntimeError):
    """Base error for catalog use cases and ports."""


class CatalogNotFoundError(CatalogError):
    """Raised when a scoped catalog record does not exist."""


class CatalogDuplicateError(CatalogError):
    """Raised when a catalog identity is already owned by another record."""


class CatalogConcurrencyError(CatalogError):
    """Raised when a catalog write loses a classified concurrency race."""


class CatalogConflictError(CatalogError):
    """Raised when a write conflicts with immutable catalog history."""


class CatalogReferenceError(CatalogConflictError):
    """Raised when a catalog record references missing or foreign state."""


class CatalogPersistenceError(CatalogError):
    """Raised when the catalog operational store fails unexpectedly."""
