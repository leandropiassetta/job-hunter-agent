import { type OperationId, operations } from "./generated/operations";
import type {
  AuthMode,
  Decision,
  Filters,
  JobRequest,
  JobImportResponse,
  LocationGroupCatalog,
  OpportunityDetail,
  OpportunityPage,
  Overview,
  ProfileRequest,
  ProfileResponse,
  ProfileSaveResponse,
  ResumeTextRequest,
  ResumeTextResponse,
  Session,
  SourceStatusList,
} from "./types";

const CSRF_COOKIE = "__Host-job_hunter_csrf";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
export const REQUEST_TIMEOUT_MS = 30_000;

/**
 * HTTP statuses the API emits to refuse a request without writing anything:
 * raised before the Unit of Work commits, by the request limit or host
 * middleware, or by a commit that failed and was rolled back (integrity or
 * serialization conflicts). Any other non-success status to a mutation
 * (5xx, including 502 and 504 from intermediaries, or a status the API does
 * not emit) leaves the outcome unknown. This is transport policy, not schema.
 */
export const REFUSAL_STATUSES: ReadonlySet<number> = new Set([400, 401, 403, 404, 409, 413, 422]);

const UNKNOWN_OUTCOME =
  "O resultado da operação é desconhecido. Repetir é seguro: a operação não será duplicada.";

/**
 * A non-success HTTP status. A status in REFUSAL_STATUSES is a refusal with
 * nothing written; any other status to a mutation leaves the outcome unknown.
 */
export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
    readonly outcomeUnknown: boolean = false,
  ) {
    super(outcomeUnknown ? `${message}. ${UNKNOWN_OUTCOME}` : message);
  }
}

export class UnauthorizedError extends ApiError {}

/**
 * No answer satisfying the generated operation contract: network failure,
 * interruption, timeout, redirect, or a success status or body other than the
 * contracted one. For a mutation the outcome is unknown and the retry is safe.
 */
export class TransportError extends Error {
  constructor(readonly outcomeUnknown: boolean) {
    super(
      outcomeUnknown
        ? `Sem resposta válida do servidor. ${UNKNOWN_OUTCOME}`
        : "Falha de comunicação com o servidor. Tente novamente.",
    );
  }
}

export function isOutcomeUnknown(error: unknown): boolean {
  return (
    (error instanceof TransportError || error instanceof ApiError) && error.outcomeUnknown
  );
}

function csrfToken(): string | null {
  const entry = document.cookie.split("; ").find((value) => value.startsWith(`${CSRF_COOKIE}=`));
  return entry ? decodeURIComponent(entry.slice(CSRF_COOKIE.length + 1)) : null;
}

function parseJson(text: string): { valid: true; value: unknown } | { valid: false } {
  if (!text) return { valid: false };
  try {
    return { valid: true, value: JSON.parse(text) };
  } catch {
    return { valid: false };
  }
}

function errorMessage(text: string, status: number): string {
  const parsed = parseJson(text);
  if (parsed.valid && parsed.value && typeof parsed.value === "object" && "detail" in parsed.value) {
    const detail = (parsed.value as { detail: unknown }).detail;
    if (typeof detail === "string") return detail;
    if (Array.isArray(detail)) {
      return detail
        .map((item) => {
          const entry = item as { loc?: unknown[]; msg?: string };
          const field = (entry.loc ?? []).slice(1).join(".");
          return field ? `${field}: ${entry.msg ?? "inválido"}` : (entry.msg ?? "inválido");
        })
        .join("; ");
    }
  }
  return `Falha HTTP ${status}`;
}

type Result<Id extends OperationId> = (typeof operations)[Id]["validate"] extends (
  data: unknown,
) => data is infer T
  ? T
  : null;

interface Call {
  params?: Record<string, string>;
  query?: URLSearchParams;
  headers?: Headers;
  body?: unknown;
}

function url<Id extends OperationId>(id: Id, call: Call): string {
  const path = operations[id].path.replace(/\{(\w+)\}/g, (_match, name: string) => {
    const value = call.params?.[name];
    if (value === undefined) throw new Error(`missing path parameter ${name}`);
    return encodeURIComponent(value);
  });
  const query = call.query?.toString();
  return query ? `${path}?${query}` : path;
}

/**
 * The single HTTP transport of the SPA. Method, path, success status and body
 * structure come from the contract generated for the operation; every request
 * runs under one timeout signal that also covers reading the body and never
 * follows redirects.
 */
async function exchange<Id extends OperationId>(
  id: Id,
  call: Call,
  timeoutMs: number,
): Promise<Result<Id>> {
  const contract = operations[id];
  const mutation = !SAFE_METHODS.has(contract.method);
  const headers = new Headers(call.headers);
  if (call.body !== undefined) headers.set("Content-Type", "application/json");
  let status: number;
  let text: string;
  try {
    const response = await fetch(url(id, call), {
      method: contract.method,
      headers,
      body: call.body === undefined ? undefined : JSON.stringify(call.body),
      credentials: "same-origin",
      redirect: "error",
      signal: AbortSignal.timeout(timeoutMs),
    });
    status = response.status;
    text = await response.text();
  } catch {
    throw new TransportError(mutation);
  }

  if (status >= 200 && status < 300) {
    if (status === contract.status) {
      const validate = contract.validate as ((data: unknown) => boolean) | null;
      if (validate === null) return null as Result<Id>;
      const parsed = parseJson(text);
      if (parsed.valid && validate(parsed.value)) return parsed.value as Result<Id>;
    }
    throw new TransportError(mutation);
  }
  if (status === 401) throw new UnauthorizedError(401, "Sessão expirada ou token inválido");
  const refused = REFUSAL_STATUSES.has(status);
  throw new ApiError(status, errorMessage(text, status), mutation && !refused);
}

/**
 * Same-origin client. The local bearer token stays in memory only; in OIDC
 * mode the session cookie is HttpOnly and mutations carry the CSRF token.
 */
export class ApiClient {
  // Request ids of mutations whose outcome is unknown, keyed by operation and
  // payload, so a retry reuses the id and the server returns the first result.
  private readonly pendingRequests = new Map<string, string>();

  constructor(
    readonly mode: AuthMode,
    private readonly token: string | null,
    private readonly newRequestId: () => string = () => crypto.randomUUID(),
    private readonly timeoutMs: number = REQUEST_TIMEOUT_MS,
  ) {}

  private request<Id extends OperationId>(id: Id, call: Call = {}): Promise<Result<Id>> {
    const headers = new Headers();
    if (this.mode === "local" && this.token) {
      headers.set("Authorization", `Bearer ${this.token}`);
    } else if (!SAFE_METHODS.has(operations[id].method)) {
      const csrf = csrfToken();
      if (csrf) headers.set("X-CSRF-Token", csrf);
    }
    return exchange(id, { ...call, headers }, this.timeoutMs);
  }

  private async withRequestId<T>(scope: string, run: (requestId: string) => Promise<T>): Promise<T> {
    const requestId = this.pendingRequests.get(scope) ?? this.newRequestId();
    this.pendingRequests.set(scope, requestId);
    try {
      const result = await run(requestId);
      this.pendingRequests.delete(scope);
      return result;
    } catch (error) {
      if (!isOutcomeUnknown(error)) this.pendingRequests.delete(scope);
      throw error;
    }
  }

  session(): Promise<Session> {
    return this.request("session");
  }

  profile(): Promise<ProfileResponse> {
    return this.request("get_profile");
  }

  // Idempotent by content on the server: same content, source and actor
  // return the active versions without creating new ones.
  saveProfile(payload: ProfileRequest): Promise<ProfileSaveResponse> {
    return this.request("save_profile", { body: payload });
  }

  // Idempotent by content on the server: the key is the canonical content,
  // URL and owner, so the same paste returns the same posting.
  importJob(payload: JobRequest): Promise<JobImportResponse> {
    return this.request("import_pasted_opportunity", { body: payload });
  }

  // Writes nothing: the server returns the text of the document and keeps
  // neither the document nor the text; the same document yields the same text.
  extractResumeText(payload: ResumeTextRequest): Promise<ResumeTextResponse> {
    return this.request("extract_resume_text", { body: payload });
  }

  opportunities(filters: Filters, cursor: string | null): Promise<OpportunityPage> {
    const query = new URLSearchParams();
    if (filters.search.trim()) query.set("search", filters.search.trim());
    if (filters.decision) query.set("decision", filters.decision);
    if (filters.availability) query.set("availability", filters.availability);
    if (filters.recommendation) query.set("recommendation", filters.recommendation);
    if (filters.applied !== null) query.set("applied", String(filters.applied));
    if (cursor) query.set("cursor", cursor);
    return this.request("list_opportunities", { query });
  }

  /** Real counts (22C); `newSince` only with a known previous visit. */
  overview(newSince: Date | null): Promise<Overview> {
    const query = new URLSearchParams();
    if (newSince) query.set("new_since", newSince.toISOString());
    return this.request("get_overview", { query });
  }

  /** Registered collection state per source (not a list of enabled sources). */
  sources(): Promise<SourceStatusList> {
    return this.request("list_source_states");
  }

  /** Location groups of the policy the matching uses. */
  locationGroups(): Promise<LocationGroupCatalog> {
    return this.request("list_location_groups");
  }

  opportunity(id: string): Promise<OpportunityDetail> {
    return this.request("get_opportunity", { params: { opportunity_id: id } });
  }

  evaluate(id: string): Promise<unknown> {
    return this.withRequestId(`evaluate:${id}`, (requestId) =>
      this.request("evaluate_opportunity", {
        params: { opportunity_id: id },
        body: { request_id: requestId },
      }),
    );
  }

  setDecision(id: string, decision: Decision, expectedRevision: number): Promise<unknown> {
    return this.withRequestId(`decision:${id}:${decision}:${expectedRevision}`, (requestId) =>
      this.request("set_decision", {
        params: { opportunity_id: id },
        body: { request_id: requestId, decision, expected_revision: expectedRevision },
      }),
    );
  }

  recordApplication(
    id: string,
    sourcePostingId: string,
    appliedAt: string,
    note: string | null,
  ): Promise<unknown> {
    const scope = `application:${id}:${sourcePostingId}:${appliedAt}:${note ?? ""}`;
    return this.withRequestId(scope, (requestId) =>
      this.request("record_manual_application", {
        params: { opportunity_id: id },
        body: {
          request_id: requestId,
          source_posting_id: sourcePostingId,
          applied_at: appliedAt,
          note,
        },
      }),
    );
  }

  // The logout requires the authenticated principal, so repeating it after the
  // revocation answers 401, treated as an ended session.
  logout(): Promise<unknown> {
    return this.request("logout");
  }
}

export async function authMode(timeoutMs: number = REQUEST_TIMEOUT_MS): Promise<AuthMode> {
  const config = await exchange("authentication_configuration", {}, timeoutMs);
  return config.mode;
}
