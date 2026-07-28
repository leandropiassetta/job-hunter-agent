"""Repository port for tenant-owned opportunity decisions and applications."""

from typing import Protocol
from uuid import UUID

from job_hunter.domain.user_opportunities import (
    ManualApplication,
    OpportunityStateChange,
    UserOpportunityState,
)


class OpportunityInteractionRepository(Protocol):
    def lock_identity(self, user_id: UUID, opportunity_id: UUID) -> None: ...

    def save_state(self, state: UserOpportunityState) -> None: ...

    def get_state(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> UserOpportunityState | None: ...

    def save_change(self, change: OpportunityStateChange) -> None: ...

    def get_change_by_request(
        self,
        user_id: UUID,
        change_request_id: UUID,
    ) -> OpportunityStateChange | None: ...

    def list_changes(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[OpportunityStateChange]: ...

    def save_application(self, application: ManualApplication) -> None: ...

    def get_application_by_request(
        self,
        user_id: UUID,
        application_request_id: UUID,
    ) -> ManualApplication | None: ...

    def get_application_by_channel(
        self,
        user_id: UUID,
        opportunity_id: UUID,
        source_posting_id: UUID,
    ) -> ManualApplication | None: ...

    def list_applications(
        self,
        user_id: UUID,
        opportunity_id: UUID,
    ) -> list[ManualApplication]: ...
