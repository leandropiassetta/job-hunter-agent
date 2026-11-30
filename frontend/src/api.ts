import { type Contract, REFUSAL_STATUSES, contracts } from "./contracts";
import type {
  AuthMode,
  Decision,
  Filters,
  JobContent,
  JobImportResponse,
  OpportunityDetail,
  OpportunityPage,
  PreferenceContent,
  ProfileResponse,
  ProfileSaveResponse,
  ResumeContent,
  Session,
} from "./types";

const CSRF_COOKIE = "__Host-job_hunter_csrf";
const SAFE_METHODS = new Set(["GET", "HEAD", "OPTIONS"]);
export const REQUEST_TIMEOUT_MS = 30_000;

const UNKNOWN_OUTCOME =
  "O resultado da operacao e desconhecido. Repetir e seguro: a operacao nao sera duplicada.";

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
 * No answer satisfying the operation contract: network failure, interruption,
 * timeout, redirect, or a success status or body other than the contracted
 * one. For a mutation the outcome is unknown and the retry is safe.
 */
export class TransportError extends Error {
  constructor(readonly outcomeUnknown: boolean) {
    super(
      outcomeUnknown
        ? `Sem resposta valida do servidor. ${UNKNOWN_OUTCOME}`
        : "Falha de comunicacao com o servidor. Tente novamente.",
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
          return field ? `${field}: ${entry.msg ?? "invalido"}` : (entry.msg ?? "invalido");
        })
        .join("; ");
    }
  }
  return `Falha HTTP ${status}`;
}

/**
 * The single HTTP transport of the SPA. Every request, including the
 * bootstrap, runs under one timeout signal that also covers reading the body,
 * never follows redirects, and succeeds only when the status and the body
 * satisfy the operation contract.
 */
async function exchange<T>(
  path: string,
  init: RequestInit,
  contract: Contract<T>,
  timeoutMs: number,
): Promise<T> {
  const method = (init.method ?? "GET").toUpperCase();
  const mutation = !SAFE_METHODS.has(method);
  let status: number;
  let text: string;
  try {
    const response = await fetch(path, {
      ...init,
      method,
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
      if (contract.body === null) return null as T;
      const parsed = parseJson(text);
      if (parsed.valid && contract.body(parsed.value)) return parsed.value;
    }
    throw new TransportError(mutation);
  }
  if (status === 401) throw new UnauthorizedError(401, "Sessao expirada ou token invalido");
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

  private request<T>(path: string, contract: Contract<T>, init: RequestInit = {}): Promise<T> {
    const method = (init.method ?? "GET").toUpperCase();
    const headers = new Headers(init.headers);
    if (this.mode === "local" && this.token) {
      headers.set("Authorization", `Bearer ${this.token}`);
    } else if (!SAFE_METHODS.has(method)) {
      const csrf = csrfToken();
      if (csrf) headers.set("X-CSRF-Token", csrf);
    }
    if (init.body !== undefined && !headers.has("Content-Type")) {
      headers.set("Content-Type", "application/json");
    }
    return exchange(path, { ...init, method, headers }, contract, this.timeoutMs);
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
    return this.request("/api/v1/session", contracts.session);
  }

  profile(): Promise<ProfileResponse> {
    return this.request("/api/v1/profile", contracts.profile);
  }

  // Idempotent by content on the server: same content, source and actor
  // return the active versions without creating new ones.
  saveProfile(payload: {
    display_name: string | null;
    resume: ResumeContent;
    preferences: PreferenceContent;
  }): Promise<ProfileSaveResponse> {
    return this.request("/api/v1/profile", contracts.profileSave, {
      method: "PUT",
      body: JSON.stringify(payload),
    });
  }

  // Idempotent by content on the server: the key is the canonical content,
  // URL and owner, so the same paste returns the same posting.
  importJob(payload: { original_url: string | null; job: JobContent }): Promise<JobImportResponse> {
    return this.request("/api/v1/opportunities/manual", contracts.jobImport, {
      method: "POST",
      body: JSON.stringify(payload),
    });
  }

  opportunities(filters: Filters, cursor: string | null): Promise<OpportunityPage> {
    const params = new URLSearchParams();
    if (filters.search.trim()) params.set("search", filters.search.trim());
    if (filters.decision) params.set("decision", filters.decision);
    if (filters.availability) params.set("availability", filters.availability);
    if (cursor) params.set("cursor", cursor);
    return this.request(`/api/v1/opportunities?${params.toString()}`, contracts.opportunityPage);
  }

  opportunity(id: string): Promise<OpportunityDetail> {
    return this.request(
      `/api/v1/opportunities/${encodeURIComponent(id)}`,
      contracts.opportunityDetail,
    );
  }

  evaluate(id: string): Promise<unknown> {
    return this.withRequestId(`evaluate:${id}`, (requestId) =>
      this.request(`/api/v1/opportunities/${encodeURIComponent(id)}/evaluate`, contracts.evaluation, {
        method: "POST",
        body: JSON.stringify({ request_id: requestId }),
      }),
    );
  }

  setDecision(id: string, decision: Decision, expectedRevision: number): Promise<unknown> {
    return this.withRequestId(`decision:${id}:${decision}:${expectedRevision}`, (requestId) =>
      this.request(`/api/v1/opportunities/${encodeURIComponent(id)}/decision`, contracts.decision, {
        method: "PUT",
        body: JSON.stringify({
          request_id: requestId,
          decision,
          expected_revision: expectedRevision,
        }),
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
      this.request(
        `/api/v1/opportunities/${encodeURIComponent(id)}/applications/manual`,
        contracts.application,
        {
          method: "POST",
          body: JSON.stringify({
            request_id: requestId,
            source_posting_id: sourcePostingId,
            applied_at: appliedAt,
            note,
          }),
        },
      ),
    );
  }

  // A repeated logout ends in 204 or, once the session is revoked, in 401.
  logout(): Promise<unknown> {
    return this.request("/api/v1/auth/logout", contracts.logout, { method: "POST" });
  }
}

export async function authMode(timeoutMs: number = REQUEST_TIMEOUT_MS): Promise<AuthMode> {
  const config = await exchange("/api/v1/auth/config", {}, contracts.authConfig, timeoutMs);
  return config.mode;
}
