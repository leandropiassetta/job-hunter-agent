"""Transactional identity binding, sign-in, session validation and revocation."""

from __future__ import annotations

import hashlib
import secrets
from uuid import UUID

from pydantic import AwareDatetime, ConfigDict, Field, SecretStr, model_validator

from job_hunter.application.identity_errors import (
    IdentityAccessDeniedError,
    IdentityConflictError,
    IdentityNotFoundError,
    IdentityReferenceError,
)
from job_hunter.application.identity_uow import IdentityUnitOfWorkFactory
from job_hunter.domain.identity import (
    ExternalIdentityBinding,
    WebSession,
    normalize_oidc_issuer,
    validate_oidc_subject,
)
from job_hunter.domain.models import DomainModel, NonEmptyString
from job_hunter.domain.profile import User


def hash_session_secret(value: str) -> str:
    return hashlib.sha256(value.encode("utf-8")).hexdigest()


class ImmutableIdentityCommand(DomainModel):
    model_config = ConfigDict(frozen=True)


class BindExternalIdentityCommand(ImmutableIdentityCommand):
    user_id: UUID
    issuer: str
    subject: str = Field(min_length=1, max_length=512)
    recorded_at: AwareDatetime
    actor: NonEmptyString = Field(max_length=256)


class SignInExternalIdentityCommand(ImmutableIdentityCommand):
    issuer: str
    subject: str = Field(min_length=1, max_length=512)
    account_display_name: NonEmptyString | None = None
    authenticated_at: AwareDatetime
    session_expires_at: AwareDatetime
    allow_registration: bool = False

    @model_validator(mode="after")
    def registration_requires_name(self) -> SignInExternalIdentityCommand:
        if self.allow_registration and self.account_display_name is None:
            raise ValueError("registration requires a provider-supplied account display name")
        if self.session_expires_at <= self.authenticated_at:
            raise ValueError("session expiration must follow authentication")
        return self


class RevokeExternalIdentityCommand(ImmutableIdentityCommand):
    identity_id: UUID
    revoked_at: AwareDatetime
    actor: NonEmptyString = Field(max_length=256)


class RevokeWebSessionCommand(ImmutableIdentityCommand):
    raw_session_token: SecretStr = Field(min_length=32, max_length=256)
    revoked_at: AwareDatetime
    actor: NonEmptyString = Field(max_length=256)


class IssuedWebSession(ImmutableIdentityCommand):
    identity: ExternalIdentityBinding
    user: User
    session: WebSession
    raw_session_token: SecretStr
    raw_csrf_token: SecretStr
    registered_user: bool


class ValidatedWebSession(ImmutableIdentityCommand):
    identity: ExternalIdentityBinding
    user: User
    session: WebSession


class IdentityService:
    def __init__(self, unit_of_work_factory: IdentityUnitOfWorkFactory) -> None:
        self._unit_of_work_factory = unit_of_work_factory

    def bind_identity(
        self,
        command: BindExternalIdentityCommand,
    ) -> ExternalIdentityBinding:
        issuer = normalize_oidc_issuer(command.issuer)
        subject = validate_oidc_subject(command.subject)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.identities.lock_issuer_subject(issuer, subject)
            user = unit_of_work.profiles.get_user_for_update(command.user_id)
            if user is None:
                raise IdentityReferenceError("identity user was not found")
            existing = unit_of_work.identities.get_by_issuer_subject(issuer, subject)
            if existing is not None:
                if existing.user_id != command.user_id:
                    raise IdentityConflictError("external identity already belongs to another user")
                return existing
            identity = ExternalIdentityBinding(
                user_id=command.user_id,
                issuer=issuer,
                subject=subject,
                created_at=command.recorded_at,
                created_by=command.actor,
            )
            unit_of_work.identities.save(identity)
            unit_of_work.commit()
            return identity

    def sign_in(
        self,
        command: SignInExternalIdentityCommand,
    ) -> IssuedWebSession:
        issuer = normalize_oidc_issuer(command.issuer)
        subject = validate_oidc_subject(command.subject)
        with self._unit_of_work_factory() as unit_of_work:
            unit_of_work.identities.lock_issuer_subject(issuer, subject)
            identity = unit_of_work.identities.get_by_issuer_subject_for_update(
                issuer,
                subject,
            )
            registered_user = False
            if identity is None:
                if not command.allow_registration:
                    raise IdentityNotFoundError("external identity is not registered")
                assert command.account_display_name is not None
                user = User(
                    display_name=command.account_display_name,
                    created_at=command.authenticated_at,
                    updated_at=command.authenticated_at,
                )
                unit_of_work.profiles.save_user(user)
                identity = ExternalIdentityBinding(
                    user_id=user.user_id,
                    issuer=issuer,
                    subject=subject,
                    created_at=command.authenticated_at,
                    created_by="oidc-registration",
                )
                unit_of_work.identities.save(identity)
                registered_user = True
            else:
                if identity.is_revoked:
                    raise IdentityAccessDeniedError("external identity is revoked")
                existing_user = unit_of_work.profiles.get_user_for_update(identity.user_id)
                if existing_user is None:
                    raise IdentityReferenceError("identity references an unknown user")
                user = existing_user

            authenticated_identity = identity.record_authentication(command.authenticated_at)
            unit_of_work.identities.save(authenticated_identity)
            raw_session_token = secrets.token_urlsafe(32)
            raw_csrf_token = secrets.token_urlsafe(32)
            session = WebSession(
                identity_id=authenticated_identity.identity_id,
                user_id=authenticated_identity.user_id,
                token_sha256=hash_session_secret(raw_session_token),
                csrf_sha256=hash_session_secret(raw_csrf_token),
                created_at=command.authenticated_at,
                expires_at=command.session_expires_at,
            )
            unit_of_work.sessions.save(session)
            unit_of_work.commit()
            return IssuedWebSession(
                identity=authenticated_identity,
                user=user,
                session=session,
                raw_session_token=SecretStr(raw_session_token),
                raw_csrf_token=SecretStr(raw_csrf_token),
                registered_user=registered_user,
            )

    def validate_session(
        self,
        raw_session_token: str,
        *,
        checked_at: AwareDatetime,
    ) -> ValidatedWebSession | None:
        if not 32 <= len(raw_session_token) <= 256:
            return None
        token_sha256 = hash_session_secret(raw_session_token)
        with self._unit_of_work_factory() as unit_of_work:
            session = unit_of_work.sessions.get_by_token_hash(token_sha256)
            if session is None or not session.is_active_at(checked_at):
                return None
            identity = unit_of_work.identities.get_by_id(session.identity_id)
            if identity is None or identity.is_revoked or identity.user_id != session.user_id:
                return None
            user = unit_of_work.profiles.get_user(session.user_id)
            if user is None:
                return None
            return ValidatedWebSession(identity=identity, user=user, session=session)

    def revoke_session(self, command: RevokeWebSessionCommand) -> WebSession:
        token_sha256 = hash_session_secret(command.raw_session_token.get_secret_value())
        with self._unit_of_work_factory() as unit_of_work:
            session = unit_of_work.sessions.get_by_token_hash_for_update(token_sha256)
            if session is None:
                raise IdentityNotFoundError("web session was not found")
            if session.revoked_at is not None:
                return session
            revoked = session.revoke(revoked_at=command.revoked_at, actor=command.actor)
            unit_of_work.sessions.save(revoked)
            unit_of_work.commit()
            return revoked

    def revoke_identity(
        self,
        command: RevokeExternalIdentityCommand,
    ) -> ExternalIdentityBinding:
        with self._unit_of_work_factory() as unit_of_work:
            identity = unit_of_work.identities.get_by_id_for_update(command.identity_id)
            if identity is None:
                raise IdentityNotFoundError("external identity was not found")
            if identity.is_revoked:
                return identity
            revoked = identity.revoke(revoked_at=command.revoked_at, actor=command.actor)
            unit_of_work.identities.save(revoked)
            unit_of_work.commit()
            return revoked
