"""Stable application errors for user opportunity interactions."""


class OpportunityInteractionError(Exception):
    """Base error exposed by the interaction application boundary."""


class OpportunityInteractionNotFoundError(OpportunityInteractionError):
    """A required user, opportunity or publication was not found."""


class OpportunityInteractionReferenceError(OpportunityInteractionError):
    """An interaction references foreign or inaccessible state."""


class OpportunityInteractionConflictError(OpportunityInteractionError):
    """The requested interaction conflicts with current state."""


class OpportunityInteractionDuplicateError(OpportunityInteractionError):
    """An interaction identity already exists."""


class OpportunityInteractionConcurrencyError(OpportunityInteractionError):
    """A transient concurrent write prevented the operation."""


class OpportunityInteractionPersistenceError(OpportunityInteractionError):
    """The interaction operational store failed."""
