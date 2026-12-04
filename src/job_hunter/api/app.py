"""FastAPI composition root for the authenticated dashboard."""

from __future__ import annotations

import secrets
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import UTC, datetime, timedelta
from pathlib import Path
from typing import Annotated, cast
from uuid import UUID

from fastapi import (
    Body,
    Depends,
    FastAPI,
    Header,
    HTTPException,
    Query,
    Request,
    Response,
    status,
)
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from fastapi.staticfiles import StaticFiles
from pydantic import AwareDatetime, SecretStr
from sqlalchemy import Engine, text
from sqlalchemy.exc import SQLAlchemyError
from starlette.concurrency import run_in_threadpool
from starlette.middleware.base import RequestResponseEndpoint
from starlette.middleware.trustedhost import TrustedHostMiddleware

from job_hunter.api.authentication import (
    CSRF_COOKIE_NAME,
    SESSION_COOKIE_NAME,
    AuthenticatedPrincipal,
    BearerAuthenticator,
    LocalBearerAuthenticator,
    PersistentSessionAuthenticator,
    SessionAuthenticator,
)
from job_hunter.api.payloads import (
    build_dashboard_job_command,
    build_dashboard_profile_command,
    decode_resume_document,
)
from job_hunter.api.request_limits import RequestBodyLimitMiddleware
from job_hunter.api.schemas import (
    MAX_RESUME_TEXT_REQUEST_BYTES,
    AuthenticationConfigurationResponse,
    DashboardJobRequest,
    DashboardProfileRequest,
    DashboardProfileResponse,
    EvaluateOpportunityRequest,
    EvaluateOpportunityResponse,
    JobImportResponse,
    ProfileImportResponse,
    RecordManualApplicationRequest,
    RecordManualApplicationResponse,
    ResumeTextRequest,
    ResumeTextResponse,
    SetDecisionRequest,
    SetDecisionResponse,
)
from job_hunter.api.settings import ApiSettings, AuthenticationMode
from job_hunter.application.catalog import CatalogService
from job_hunter.application.catalog_errors import (
    CatalogConcurrencyError,
    CatalogConflictError,
    CatalogDuplicateError,
    CatalogError,
    CatalogNotFoundError,
    CatalogPersistenceError,
)
from job_hunter.application.dashboard import (
    DashboardFilters,
    DashboardOverview,
    DashboardQueryService,
    DashboardSession,
    LocationGroupCatalog,
    OpportunityDetail,
    OpportunityPage,
    SourceStatusList,
    location_group_catalog,
)
from job_hunter.application.identity import (
    IdentityService,
    RevokeWebSessionCommand,
    SignInExternalIdentityCommand,
    hash_session_secret,
)
from job_hunter.application.identity_errors import (
    IdentityAccessDeniedError,
    IdentityConcurrencyError,
    IdentityConflictError,
    IdentityDuplicateError,
    IdentityError,
    IdentityNotFoundError,
    IdentityPersistenceError,
)
from job_hunter.application.matching import (
    EvaluateOpportunityCommand,
    MatchingService,
)
from job_hunter.application.matching_errors import (
    MatchingConcurrencyError,
    MatchingConflictError,
    MatchingDuplicateError,
    MatchingError,
    MatchingNotFoundError,
    MatchingPersistenceError,
)
from job_hunter.application.oidc_authorization import (
    ConsumeOidcAuthorizationCommand,
    OidcAuthorizationService,
    OidcSecretProtector,
    StartOidcAuthorizationCommand,
)
from job_hunter.application.oidc_client import OidcClient, OidcClientError
from job_hunter.application.opportunity_errors import (
    OpportunityInteractionConcurrencyError,
    OpportunityInteractionConflictError,
    OpportunityInteractionDuplicateError,
    OpportunityInteractionError,
    OpportunityInteractionNotFoundError,
    OpportunityInteractionPersistenceError,
)
from job_hunter.application.opportunity_interactions import (
    OpportunityInteractionService,
    RecordManualApplicationCommand,
    SetOpportunityDecisionCommand,
)
from job_hunter.application.profile import ProfileService
from job_hunter.application.profile_errors import (
    IncompleteProfileError,
    ProfileConflictError,
    ProfileError,
    ProfileNotFoundError,
    ProfilePersistenceError,
)
from job_hunter.config.loader import load_business_rules
from job_hunter.domain.catalog import CatalogScope
from job_hunter.domain.enums import (
    JobAvailability,
    MatchAnalysisStatus,
    MatchRecommendation,
    OpportunityDecision,
)
from job_hunter.infrastructure import resume_document
from job_hunter.infrastructure.authlib_oidc import AuthlibOidcClient
from job_hunter.infrastructure.database import (
    SqlAlchemyCatalogUnitOfWorkFactory,
    SqlAlchemyIdentityUnitOfWorkFactory,
    SqlAlchemyMatchingUnitOfWorkFactory,
    SqlAlchemyOpportunityInteractionUnitOfWorkFactory,
    SqlAlchemyProfileUnitOfWorkFactory,
    create_database_engine,
)
from job_hunter.infrastructure.database.dashboard_query import (
    DashboardQueryError,
    InvalidDashboardCursorError,
    SqlAlchemyDashboardQueryRepository,
)
from job_hunter.infrastructure.local_job_import import (
    MAX_LOCAL_JOB_BYTES,
    LocalJobFileTooLargeError,
    LocalJobImportError,
    build_manual_job_import_from_toml,
)
from job_hunter.infrastructure.local_profile_import import (
    MAX_LOCAL_PROFILE_BYTES,
    LocalProfileImportError,
    ProfileImportFileTooLargeError,
    build_profile_import_from_toml,
)
from job_hunter.infrastructure.oidc_secret_protector import FernetOidcSecretProtector
from job_hunter.infrastructure.resume_document import (
    RefusalCode,
    ResumeDocumentRefusedError,
)

_bearer = HTTPBearer(auto_error=False)
_static_root = Path(__file__).with_name("static")
_max_request_body_bytes = max(MAX_LOCAL_PROFILE_BYTES, MAX_LOCAL_JOB_BYTES)
_RESUME_TEXT_PATH = "/api/v1/profile/resume-text"

# Fixed refusal details of the resume text extraction; never document content.
_RESUME_REFUSALS: dict[RefusalCode, tuple[int, str]] = {
    RefusalCode.INVALID_BASE64: (422, "conteudo do documento invalido"),
    RefusalCode.UNSUPPORTED_TYPE: (422, "formato nao suportado; envie PDF ou DOCX"),
    RefusalCode.TYPE_MISMATCH: (422, "o conteudo nao corresponde ao tipo informado"),
    RefusalCode.ENCRYPTED: (422, "documento protegido por senha"),
    RefusalCode.MACRO_ENABLED: (422, "documento com macros nao e aceito"),
    RefusalCode.INVALID_PACKAGE: (422, "documento DOCX invalido"),
    RefusalCode.TOO_LARGE: (413, "documento acima do tamanho maximo"),
    RefusalCode.TOO_MANY_PAGES: (422, "documento com paginas demais"),
    RefusalCode.ARCHIVE_LIMITS: (422, "documento excede os limites de conteudo"),
    RefusalCode.FORBIDDEN_XML: (422, "documento com estrutura XML nao permitida"),
    RefusalCode.NO_TEXT: (
        422,
        "nenhum texto encontrado; o documento pode ser digitalizado, cole o texto",
    ),
    RefusalCode.TEXT_TOO_LONG: (422, "texto extraido acima do tamanho maximo"),
    RefusalCode.PROCESSING_LIMIT: (422, "documento excedeu o limite de processamento"),
    RefusalCode.UNREADABLE: (422, "documento nao pode ser lido"),
    RefusalCode.BUSY: (503, "extracao ocupada; tente novamente em instantes"),
}


class _Container:
    def __init__(
        self,
        settings: ApiSettings,
        engine: Engine,
        bearer_authenticator: BearerAuthenticator | None,
        session_authenticator: SessionAuthenticator | None,
        identities: IdentityService | None,
        oidc_authorizations: OidcAuthorizationService | None,
        oidc_client: OidcClient | None,
    ) -> None:
        self.settings = settings
        self.engine = engine
        self.bearer_authenticator = bearer_authenticator
        self.session_authenticator = session_authenticator
        self.identities = identities
        self.oidc_authorizations = oidc_authorizations
        self.oidc_client = oidc_client
        self.rules = load_business_rules(settings.rules_path)
        self.profile = ProfileService(SqlAlchemyProfileUnitOfWorkFactory(engine))
        self.catalog = CatalogService(SqlAlchemyCatalogUnitOfWorkFactory(engine))
        self.matching = MatchingService(SqlAlchemyMatchingUnitOfWorkFactory(engine))
        self.interactions = OpportunityInteractionService(
            SqlAlchemyOpportunityInteractionUnitOfWorkFactory(engine)
        )
        self.dashboard = DashboardQueryService(SqlAlchemyDashboardQueryRepository(engine))


async def _current_principal(
    request: Request,
    credentials: Annotated[
        HTTPAuthorizationCredentials | None,
        Depends(_bearer),
    ],
    csrf_token: Annotated[str | None, Header(alias="X-CSRF-Token")] = None,
) -> AuthenticatedPrincipal:
    container = cast(_Container, request.app.state.container)
    raw_session = request.cookies.get(SESSION_COOKIE_NAME)
    authenticated_session = (
        container.session_authenticator.authenticate(
            raw_session,
            authenticated_at=datetime.now(UTC),
        )
        if container.session_authenticator is not None and raw_session is not None
        else None
    )
    if authenticated_session is not None:
        if request.method not in {"GET", "HEAD", "OPTIONS"}:
            if container.settings.authentication_mode is AuthenticationMode.OIDC:
                origin = request.headers.get("Origin")
                expected_origin = container.settings.public_origin
                if (
                    origin is None
                    or expected_origin is None
                    or not secrets.compare_digest(
                        origin,
                        expected_origin,
                    )
                ):
                    raise HTTPException(
                        status_code=status.HTTP_403_FORBIDDEN,
                        detail="same-origin request required",
                    )
            csrf_cookie = request.cookies.get(CSRF_COOKIE_NAME)
            if (
                csrf_token is None
                or csrf_cookie is None
                or not secrets.compare_digest(csrf_token, csrf_cookie)
                or not secrets.compare_digest(
                    hash_session_secret(csrf_token),
                    authenticated_session.csrf_sha256,
                )
            ):
                raise HTTPException(
                    status_code=status.HTTP_403_FORBIDDEN,
                    detail="valid CSRF token required",
                )
        return authenticated_session.principal
    principal = (
        container.bearer_authenticator.authenticate(credentials.credentials)
        if (
            container.bearer_authenticator is not None
            and credentials is not None
            and credentials.scheme.casefold() == "bearer"
        )
        else None
    )
    if principal is None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="authentication required",
        )
    return principal


def _source_name(raw_value: str | None, fallback: str) -> str:
    if raw_value is None:
        return fallback
    normalized = raw_value.replace("\\", "/").rsplit("/", maxsplit=1)[-1].strip()
    if not normalized or len(normalized) > 128:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            detail="source name is invalid",
        )
    return normalized


def _scope(scope_key: str, user_id: UUID) -> CatalogScope:
    if scope_key == "shared":
        return CatalogScope.shared()
    if scope_key == f"user:{user_id}":
        return CatalogScope.private(user_id)
    raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="opportunity not found")


def create_app(
    settings: ApiSettings | None = None,
    *,
    engine: Engine | None = None,
    authenticator: BearerAuthenticator | None = None,
    session_authenticator: SessionAuthenticator | None = None,
    oidc_client: OidcClient | None = None,
    oidc_secret_protector: OidcSecretProtector | None = None,
) -> FastAPI:
    resolved_settings = settings or ApiSettings.from_environment()
    owns_engine = engine is None
    resolved_engine = engine or create_database_engine(
        resolved_settings.database_url.get_secret_value()
    )
    identities: IdentityService | None = None
    oidc_authorizations: OidcAuthorizationService | None = None
    resolved_oidc_client: OidcClient | None = None
    resolved_session_authenticator: SessionAuthenticator | None
    if resolved_settings.authentication_mode is AuthenticationMode.OIDC:
        identity_uow = SqlAlchemyIdentityUnitOfWorkFactory(resolved_engine)
        identities = IdentityService(identity_uow)
        assert resolved_settings.oidc_transaction_key is not None
        protector = oidc_secret_protector or FernetOidcSecretProtector(
            resolved_settings.oidc_transaction_key
        )
        oidc_authorizations = OidcAuthorizationService(identity_uow, protector)
        assert resolved_settings.oidc_issuer is not None
        assert resolved_settings.oidc_metadata_url is not None
        assert resolved_settings.oidc_client_id is not None
        assert resolved_settings.oidc_client_secret is not None
        resolved_oidc_client = oidc_client or AuthlibOidcClient(
            issuer=resolved_settings.oidc_issuer,
            metadata_url=resolved_settings.oidc_metadata_url,
            allowed_hosts=resolved_settings.oidc_allowed_hosts,
            client_id=resolved_settings.oidc_client_id,
            client_secret=resolved_settings.oidc_client_secret,
            redirect_uri=resolved_settings.callback_url,
            timeout_seconds=resolved_settings.oidc_http_timeout_seconds,
            max_document_bytes=resolved_settings.oidc_max_document_bytes,
        )
        resolved_session_authenticator = session_authenticator or PersistentSessionAuthenticator(
            identities
        )
        resolved_bearer_authenticator = None
    else:
        resolved_session_authenticator = session_authenticator
        if authenticator is not None:
            resolved_bearer_authenticator = authenticator
        elif session_authenticator is not None:
            resolved_bearer_authenticator = None
        else:
            assert resolved_settings.local_user_id is not None
            assert resolved_settings.local_api_token is not None
            resolved_bearer_authenticator = LocalBearerAuthenticator(
                user_id=resolved_settings.local_user_id,
                token=resolved_settings.local_api_token.get_secret_value(),
            )
    container = _Container(
        resolved_settings,
        resolved_engine,
        resolved_bearer_authenticator,
        resolved_session_authenticator,
        identities,
        oidc_authorizations,
        resolved_oidc_client,
    )

    @asynccontextmanager
    async def lifespan(_: FastAPI) -> AsyncIterator[None]:
        yield
        if owns_engine:
            resolved_engine.dispose()

    application = FastAPI(
        title="Job Hunter Agent",
        version="0.1.0",
        lifespan=lifespan,
        # Operation ids are the route function names, stable for generated contracts.
        generate_unique_id_function=lambda route: route.name,
    )
    application.state.container = container
    application.add_middleware(
        RequestBodyLimitMiddleware,
        max_body_bytes=_max_request_body_bytes,
        path_limits={_RESUME_TEXT_PATH: MAX_RESUME_TEXT_REQUEST_BYTES},
    )
    application.add_middleware(
        TrustedHostMiddleware,
        allowed_hosts=list(resolved_settings.trusted_hosts),
    )

    @application.middleware("http")
    async def security_headers(
        request: Request,
        call_next: RequestResponseEndpoint,
    ) -> Response:
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
        response.headers["Content-Security-Policy"] = (
            "default-src 'self'; script-src 'self'; style-src 'self'; "
            "img-src 'self' data:; connect-src 'self'; frame-ancestors 'none'; "
            "base-uri 'none'; object-src 'none'; form-action 'self'"
        )
        if resolved_settings.authentication_mode is AuthenticationMode.OIDC:
            response.headers["Strict-Transport-Security"] = "max-age=31536000"
        return response

    def require_opportunity(user_id: UUID, opportunity_id: UUID) -> OpportunityDetail:
        opportunity = container.dashboard.get_opportunity(user_id, opportunity_id)
        if opportunity is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="opportunity not found",
            )
        return opportunity

    @application.exception_handler(RequestValidationError)
    async def request_validation_handler(
        _: Request,
        error: RequestValidationError,
    ) -> Response:
        # Only location, message and type: never the submitted input or its
        # context, which may carry documents or personal data (ADR-0025).
        return JSONResponse(
            status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
            content={
                "detail": [
                    {"loc": list(item["loc"]), "msg": item["msg"], "type": item["type"]}
                    for item in error.errors()
                ]
            },
        )

    @application.exception_handler(InvalidDashboardCursorError)
    async def invalid_cursor_handler(
        _: Request,
        error: InvalidDashboardCursorError,
    ) -> Response:
        return _json_error(status.HTTP_400_BAD_REQUEST, str(error))

    @application.exception_handler(DashboardQueryError)
    async def dashboard_error_handler(
        _: Request,
        __: DashboardQueryError,
    ) -> Response:
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "dashboard store is unavailable",
        )

    @application.exception_handler(OidcClientError)
    async def oidc_client_error_handler(_: Request, __: OidcClientError) -> Response:
        return _json_error(
            status.HTTP_502_BAD_GATEWAY,
            "identity provider response could not be verified",
        )

    for error_type in (
        ProfileError,
        CatalogError,
        MatchingError,
        OpportunityInteractionError,
        IdentityError,
        LocalProfileImportError,
        LocalJobImportError,
    ):
        application.add_exception_handler(error_type, _domain_error_handler)

    @application.get("/api/health", include_in_schema=False)
    def health() -> dict[str, str]:
        return {"status": "ok"}

    @application.get("/api/ready", include_in_schema=False)
    def readiness() -> Response:
        try:
            with resolved_engine.connect() as connection:
                connection.execute(text("SELECT 1"))
        except SQLAlchemyError:
            return _json_error(status.HTTP_503_SERVICE_UNAVAILABLE, "database is unavailable")
        return JSONResponse(content={"status": "ready"})

    @application.get(
        "/api/v1/auth/config",
        response_model=AuthenticationConfigurationResponse,
    )
    def authentication_configuration() -> AuthenticationConfigurationResponse:
        return AuthenticationConfigurationResponse(mode=resolved_settings.authentication_mode)

    @application.get("/auth/login", include_in_schema=False)
    async def login() -> RedirectResponse:
        if (
            resolved_settings.authentication_mode is not AuthenticationMode.OIDC
            or container.oidc_authorizations is None
            or container.oidc_client is None
            or resolved_settings.oidc_issuer is None
            or resolved_settings.oidc_client_id is None
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        created_at = datetime.now(UTC)
        started = await run_in_threadpool(
            container.oidc_authorizations.start,
            StartOidcAuthorizationCommand(
                issuer=resolved_settings.oidc_issuer,
                client_id=resolved_settings.oidc_client_id,
                redirect_uri=resolved_settings.callback_url,
                created_at=created_at,
                expires_at=created_at
                + timedelta(seconds=resolved_settings.oidc_attempt_ttl_seconds),
            ),
        )
        authorization_url = await container.oidc_client.create_authorization_url(
            state=started.state,
            nonce=started.secrets.nonce,
            code_verifier=started.secrets.code_verifier,
        )
        return RedirectResponse(authorization_url, status_code=status.HTTP_303_SEE_OTHER)

    @application.get("/auth/callback", include_in_schema=False)
    async def oidc_callback(
        state_value: Annotated[
            str,
            Query(alias="state", min_length=32, max_length=256),
        ],
        code: Annotated[str | None, Query(min_length=1, max_length=4096)] = None,
        provider_error: Annotated[
            str | None,
            Query(alias="error", min_length=1, max_length=128),
        ] = None,
    ) -> RedirectResponse:
        if (
            resolved_settings.authentication_mode is not AuthenticationMode.OIDC
            or container.oidc_authorizations is None
            or container.oidc_client is None
            or container.identities is None
            or resolved_settings.oidc_issuer is None
            or resolved_settings.oidc_client_id is None
        ):
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        authenticated_at = datetime.now(UTC)
        raw_state = SecretStr(state_value)
        consumed = await run_in_threadpool(
            container.oidc_authorizations.consume,
            ConsumeOidcAuthorizationCommand(
                state=raw_state,
                expected_issuer=resolved_settings.oidc_issuer,
                expected_client_id=resolved_settings.oidc_client_id,
                expected_redirect_uri=resolved_settings.callback_url,
                consumed_at=authenticated_at,
            ),
        )
        if provider_error is not None:
            return RedirectResponse("/?auth_error=denied", status_code=status.HTTP_303_SEE_OTHER)
        if code is None:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="authorization code is required",
            )
        try:
            verified = await container.oidc_client.exchange_code(
                code=SecretStr(code),
                state=raw_state,
                nonce=consumed.secrets.nonce,
                code_verifier=consumed.secrets.code_verifier,
            )
            issued = await run_in_threadpool(
                container.identities.sign_in,
                SignInExternalIdentityCommand(
                    issuer=verified.issuer,
                    subject=verified.subject,
                    account_display_name=verified.display_name,
                    authenticated_at=authenticated_at,
                    session_expires_at=authenticated_at
                    + timedelta(seconds=resolved_settings.oidc_session_ttl_seconds),
                    allow_registration=resolved_settings.oidc_allow_registration,
                ),
            )
        except (OidcClientError, IdentityNotFoundError, IdentityAccessDeniedError):
            return RedirectResponse(
                "/?auth_error=authentication_failed",
                status_code=status.HTTP_303_SEE_OTHER,
            )
        response = RedirectResponse("/", status_code=status.HTTP_303_SEE_OTHER)
        response.set_cookie(
            SESSION_COOKIE_NAME,
            issued.raw_session_token.get_secret_value(),
            max_age=resolved_settings.oidc_session_ttl_seconds,
            secure=True,
            httponly=True,
            samesite="lax",
            path="/",
        )
        response.set_cookie(
            CSRF_COOKIE_NAME,
            issued.raw_csrf_token.get_secret_value(),
            max_age=resolved_settings.oidc_session_ttl_seconds,
            secure=True,
            httponly=False,
            samesite="lax",
            path="/",
        )
        return response

    @application.post("/api/v1/auth/logout", status_code=status.HTTP_204_NO_CONTENT)
    def logout(
        request: Request,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> Response:
        if container.identities is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND)
        raw_session = request.cookies.get(SESSION_COOKIE_NAME)
        if raw_session is None:
            raise HTTPException(
                status_code=status.HTTP_401_UNAUTHORIZED,
                detail="authentication required",
            )
        container.identities.revoke_session(
            RevokeWebSessionCommand(
                raw_session_token=SecretStr(raw_session),
                revoked_at=datetime.now(UTC),
                actor=principal.audit_actor,
            )
        )
        response = Response(status_code=status.HTTP_204_NO_CONTENT)
        response.delete_cookie(SESSION_COOKIE_NAME, secure=True, httponly=True, path="/")
        response.delete_cookie(CSRF_COOKIE_NAME, secure=True, httponly=False, path="/")
        return response

    @application.get("/api/v1/session", response_model=DashboardSession)
    def session(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> DashboardSession:
        result = container.dashboard.get_session(principal.user_id)
        if result is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="profile has not been imported",
            )
        return result

    @application.get("/api/v1/opportunities", response_model=OpportunityPage)
    def list_opportunities(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
        search: Annotated[str | None, Query(max_length=200)] = None,
        decision: OpportunityDecision | None = None,
        availability: JobAvailability | None = None,
        analysis_status: MatchAnalysisStatus | None = None,
        recommendation: MatchRecommendation | None = None,
        applied: bool | None = None,
        cursor: str | None = None,
        limit: Annotated[int, Query(ge=1, le=100)] = 25,
    ) -> OpportunityPage:
        return container.dashboard.list_opportunities(
            principal.user_id,
            filters=DashboardFilters(
                search=search,
                decision=decision,
                availability=availability,
                analysis_status=analysis_status,
                recommendation=recommendation,
                applied=applied,
            ),
            cursor=cursor,
            limit=limit,
        )

    @application.get("/api/v1/overview", response_model=DashboardOverview)
    def get_overview(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
        new_since: AwareDatetime | None = None,
    ) -> DashboardOverview:
        return container.dashboard.get_overview(
            principal.user_id,
            generated_at=datetime.now(UTC),
            new_since=new_since,
        )

    @application.get("/api/v1/sources", response_model=SourceStatusList)
    def list_source_states(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> SourceStatusList:
        del principal  # Shared state of curated public sources; still authenticated.
        return container.dashboard.list_source_states()

    @application.get("/api/v1/location-groups", response_model=LocationGroupCatalog)
    def list_location_groups(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> LocationGroupCatalog:
        del principal  # Policy data, same for every user; still authenticated.
        return location_group_catalog(container.rules)

    @application.get(
        "/api/v1/opportunities/{opportunity_id}",
        response_model=OpportunityDetail,
    )
    def get_opportunity(
        opportunity_id: UUID,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> OpportunityDetail:
        return require_opportunity(principal.user_id, opportunity_id)

    @application.get("/api/v1/profile", response_model=DashboardProfileResponse)
    def get_profile(
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> DashboardProfileResponse:
        try:
            snapshot = container.profile.get_active_profile(principal.user_id)
        except (ProfileNotFoundError, IncompleteProfileError) as error:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="profile has not been created",
            ) from error
        return DashboardProfileResponse(
            user_id=snapshot.user.user_id,
            display_name=snapshot.user.display_name,
            resume_version=snapshot.resume.version_number,
            preference_version=snapshot.preferences.version_number,
            resume=snapshot.resume.content,
            preferences=snapshot.preferences.content,
        )

    @application.put("/api/v1/profile", response_model=ProfileImportResponse)
    def save_profile(
        payload: DashboardProfileRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> ProfileImportResponse:
        try:
            existing_display_name: str | None = container.profile.get_user(
                principal.user_id
            ).display_name
        except ProfileNotFoundError:
            existing_display_name = None
        result = container.profile.import_profile(
            build_dashboard_profile_command(
                principal.user_id,
                payload,
                existing_display_name=existing_display_name,
                recorded_at=datetime.now(UTC),
                actor=principal.audit_actor,
            )
        )
        return ProfileImportResponse(
            user_id=result.user.user_id,
            resume_version=result.resume_version.version_number,
            preference_version=result.preference_version.version_number,
            resume_created=result.resume_created,
            preference_created=result.preference_created,
        )

    @application.post(_RESUME_TEXT_PATH, response_model=ResumeTextResponse)
    def extract_resume_text(
        payload: ResumeTextRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> ResumeTextResponse:
        # Synchronous on purpose: runs in the threadpool, off the event loop.
        # Nothing is stored; the user reviews the text and saves the profile.
        del principal
        try:
            extracted = resume_document.extract_resume_text(
                payload.media_type,
                decode_resume_document(payload.content_base64),
            )
        except ResumeDocumentRefusedError as error:
            status_code, detail = _RESUME_REFUSALS[error.code]
            raise HTTPException(
                status_code=status_code,
                detail=detail,
                headers={"Retry-After": "5"} if error.code is RefusalCode.BUSY else None,
            ) from None
        return ResumeTextResponse(
            media_type=extracted.media_type,
            text=extracted.text,
            page_count=extracted.page_count,
        )

    @application.post(
        "/api/v1/profile/import",
        response_model=ProfileImportResponse,
    )
    def import_profile(
        document: Annotated[bytes, Body(media_type="application/toml")],
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
        source_name: Annotated[str | None, Header(alias="X-Source-Name")] = None,
    ) -> ProfileImportResponse:
        command = build_profile_import_from_toml(
            document,
            source_reference=_source_name(source_name, "profile.toml"),
            recorded_at=datetime.now(UTC),
            actor=principal.audit_actor,
        )
        if command.user_id != principal.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="profile user does not match the authenticated user",
            )
        result = container.profile.import_profile(command)
        return ProfileImportResponse(
            user_id=result.user.user_id,
            resume_version=result.resume_version.version_number,
            preference_version=result.preference_version.version_number,
            resume_created=result.resume_created,
            preference_created=result.preference_created,
        )

    @application.post(
        "/api/v1/opportunities/import",
        response_model=JobImportResponse,
    )
    def import_opportunity(
        document: Annotated[bytes, Body(media_type="application/toml")],
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
        source_name: Annotated[str | None, Header(alias="X-Source-Name")] = None,
    ) -> JobImportResponse:
        command = build_manual_job_import_from_toml(
            document,
            source_reference=_source_name(source_name, "job.toml"),
            recorded_at=datetime.now(UTC),
        )
        if command.user_id != principal.user_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="job import user does not match the authenticated user",
            )
        result = container.catalog.import_manual_job(command)
        return JobImportResponse(
            opportunity_id=result.opportunity.opportunity_id,
            source_posting_id=result.posting.source_posting_id,
            created=result.posting_created,
        )

    @application.post("/api/v1/opportunities/manual", response_model=JobImportResponse)
    def import_pasted_opportunity(
        payload: DashboardJobRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> JobImportResponse:
        result = container.catalog.import_manual_job(
            build_dashboard_job_command(
                principal.user_id,
                payload,
                recorded_at=datetime.now(UTC),
            )
        )
        return JobImportResponse(
            opportunity_id=result.opportunity.opportunity_id,
            source_posting_id=result.posting.source_posting_id,
            created=result.posting_created,
        )

    @application.post(
        "/api/v1/opportunities/{opportunity_id}/evaluate",
        response_model=EvaluateOpportunityResponse,
    )
    def evaluate_opportunity(
        opportunity_id: UUID,
        payload: EvaluateOpportunityRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> EvaluateOpportunityResponse:
        user_id = principal.user_id
        detail = require_opportunity(user_id, opportunity_id)
        evaluated_at = datetime.now(UTC)
        result = container.matching.evaluate_opportunity(
            EvaluateOpportunityCommand(
                evaluation_request_id=payload.request_id,
                user_id=user_id,
                opportunity_id=opportunity_id,
                opportunity_scope=_scope(detail.opportunity.scope_key, user_id),
                evaluated_at=evaluated_at,
                rules=container.rules,
            )
        )
        return EvaluateOpportunityResponse(
            evaluation_id=result.evaluation.evaluation_id,
            score=result.evaluation.overall_score,
            priority=result.evaluation.priority,
            recommendation=result.evaluation.recommendation,
            created=result.created,
        )

    @application.put(
        "/api/v1/opportunities/{opportunity_id}/decision",
        response_model=SetDecisionResponse,
    )
    def set_decision(
        opportunity_id: UUID,
        payload: SetDecisionRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> SetDecisionResponse:
        user_id = principal.user_id
        detail = require_opportunity(user_id, opportunity_id)
        result = container.interactions.set_decision(
            SetOpportunityDecisionCommand(
                change_request_id=payload.request_id,
                user_id=user_id,
                opportunity_id=opportunity_id,
                opportunity_scope=_scope(detail.opportunity.scope_key, user_id),
                decision=payload.decision,
                expected_revision=payload.expected_revision,
                changed_at=datetime.now(UTC),
                actor=principal.audit_actor,
                reason=payload.reason,
            )
        )
        return SetDecisionResponse(
            decision=result.decision,
            revision=result.revision,
            created=result.created,
        )

    @application.post(
        "/api/v1/opportunities/{opportunity_id}/applications/manual",
        response_model=RecordManualApplicationResponse,
    )
    def record_manual_application(
        opportunity_id: UUID,
        payload: RecordManualApplicationRequest,
        principal: Annotated[AuthenticatedPrincipal, Depends(_current_principal)],
    ) -> RecordManualApplicationResponse:
        user_id = principal.user_id
        detail = require_opportunity(user_id, opportunity_id)
        recorded_at = datetime.now(UTC)
        if payload.applied_at > recorded_at:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_CONTENT,
                detail="application time cannot be in the future",
            )
        result = container.interactions.record_manual_application(
            RecordManualApplicationCommand(
                application_request_id=payload.request_id,
                user_id=user_id,
                opportunity_id=opportunity_id,
                opportunity_scope=_scope(detail.opportunity.scope_key, user_id),
                source_posting_id=payload.source_posting_id,
                applied_at=payload.applied_at,
                recorded_at=recorded_at,
                actor=principal.audit_actor,
                note=payload.note,
            )
        )
        return RecordManualApplicationResponse(
            application_id=result.application.application_id,
            created=result.created,
        )

    application.mount(
        "/assets",
        StaticFiles(directory=_static_root / "assets"),
        name="assets",
    )

    @application.get("/", include_in_schema=False)
    def dashboard() -> FileResponse:
        return FileResponse(_static_root / "index.html")

    return application


async def _domain_error_handler(_: Request, error: Exception) -> Response:
    if isinstance(
        error,
        (
            ProfileNotFoundError,
            CatalogNotFoundError,
            MatchingNotFoundError,
            OpportunityInteractionNotFoundError,
            IdentityNotFoundError,
        ),
    ):
        code = status.HTTP_404_NOT_FOUND
    elif isinstance(
        error,
        (
            ProfileConflictError,
            CatalogConflictError,
            CatalogDuplicateError,
            CatalogConcurrencyError,
            MatchingConflictError,
            MatchingDuplicateError,
            MatchingConcurrencyError,
            OpportunityInteractionConflictError,
            OpportunityInteractionDuplicateError,
            OpportunityInteractionConcurrencyError,
            IdentityConflictError,
            IdentityDuplicateError,
            IdentityConcurrencyError,
        ),
    ):
        code = status.HTTP_409_CONFLICT
    elif isinstance(error, IdentityAccessDeniedError):
        code = status.HTTP_403_FORBIDDEN
    elif isinstance(
        error,
        (
            ProfileImportFileTooLargeError,
            LocalJobFileTooLargeError,
        ),
    ):
        code = status.HTTP_413_CONTENT_TOO_LARGE
    elif isinstance(
        error,
        (
            ProfilePersistenceError,
            CatalogPersistenceError,
            MatchingPersistenceError,
            OpportunityInteractionPersistenceError,
            IdentityPersistenceError,
        ),
    ):
        return _json_error(
            status.HTTP_503_SERVICE_UNAVAILABLE,
            "operational store is unavailable",
        )
    else:
        code = status.HTTP_422_UNPROCESSABLE_CONTENT
    return _json_error(code, str(error))


def _json_error(status_code: int, detail: str) -> Response:
    return JSONResponse(status_code=status_code, content={"detail": detail})
