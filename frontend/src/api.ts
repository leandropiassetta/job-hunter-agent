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

export class ApiError extends Error {
  constructor(
    readonly status: number,
    message: string,
  ) {
    super(message);
  }
}

export class UnauthorizedError extends ApiError {}

/**
 * No HTTP response was received (network failure, interruption or timeout).
 * For a mutation the server outcome is unknown; every mutation of this client
 * is idempotent or revision-checked, so repeating it is safe.
 */
export class TransportError extends Error {
  constructor(readonly outcomeUnknown: boolean) {
    super(
      outcomeUnknown
        ? "Sem resposta do servidor; o resultado da operacao e desconhecido. Repetir e seguro: a operacao nao sera duplicada."
        : "Falha de comunicacao com o servidor. Tente novamente.",
    );
  }
}

function csrfToken(): string | null {
  const entry = document.cookie.split("; ").find((value) => value.startsWith(`${CSRF_COOKIE}=`));
  return entry ? decodeURIComponent(entry.slice(CSRF_COOKIE.length + 1)) : null;
}

interface Answer {
  status: number;
  ok: boolean;
  payload: unknown;
}

/**
 * The only network primitive of the SPA: every request, including the
 * bootstrap, runs under one timeout signal that also covers reading the body,
 * and any missing response becomes a TransportError.
 */
async function send(path: string, init: RequestInit, timeoutMs: number): Promise<Answer> {
  const method = (init.method ?? "GET").toUpperCase();
  try {
    const response = await fetch(path, {
      ...init,
      method,
      credentials: "same-origin",
      signal: AbortSignal.timeout(timeoutMs),
    });
    const text = response.status === 204 ? "" : await response.text();
    let payload: unknown = null;
    if (text) {
      try {
        payload = JSON.parse(text);
      } catch {
        payload = null;
      }
    }
    return { status: response.status, ok: response.ok, payload };
  } catch {
    throw new TransportError(!SAFE_METHODS.has(method));
  }
}

function errorMessage(payload: unknown, status: number): string {
  if (payload && typeof payload === "object" && "detail" in payload) {
    const detail = (payload as { detail: unknown }).detail;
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
 * Same-origin client. The local bearer token stays in memory only; in OIDC
 * mode the session cookie is HttpOnly and mutations carry the CSRF token.
 */
export class ApiClient {
  // Evaluation request ids kept until the server answers, so a retry after an
  // unknown outcome reuses the same id and never records a second evaluation.
  private readonly pendingEvaluations = new Map<string, string>();

  constructor(
    readonly mode: AuthMode,
    private readonly token: string | null,
    private readonly newRequestId: () => string = () => crypto.randomUUID(),
    private readonly timeoutMs: number = REQUEST_TIMEOUT_MS,
  ) {}

  private async request<T>(path: string, init: RequestInit = {}): Promise<T> {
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
    const answer = await send(path, { ...init, method, headers }, this.timeoutMs);
    if (answer.status === 401) {
      throw new UnauthorizedError(401, "Sessao expirada ou token invalido");
    }
    if (!answer.ok) throw new ApiError(answer.status, errorMessage(answer.payload, answer.status));
    return answer.payload as T;
  }

  session(): Promise<Session> {
    return this.request("/api/v1/session");
  }

  profile(): Promise<ProfileResponse> {
    return this.request("/api/v1/profile");
  }

  saveProfile(payload: {
    display_name: string | null;
    resume: ResumeContent;
    preferences: PreferenceContent;
  }): Promise<ProfileSaveResponse> {
    return this.request("/api/v1/profile", { method: "PUT", body: JSON.stringify(payload) });
  }

  importJob(payload: { original_url: string | null; job: JobContent }): Promise<JobImportResponse> {
    return this.request("/api/v1/opportunities/manual", {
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
    return this.request(`/api/v1/opportunities?${params.toString()}`);
  }

  opportunity(id: string): Promise<OpportunityDetail> {
    return this.request(`/api/v1/opportunities/${encodeURIComponent(id)}`);
  }

  async evaluate(id: string): Promise<unknown> {
    const requestId = this.pendingEvaluations.get(id) ?? this.newRequestId();
    this.pendingEvaluations.set(id, requestId);
    try {
      const result = await this.request(
        `/api/v1/opportunities/${encodeURIComponent(id)}/evaluate`,
        { method: "POST", body: JSON.stringify({ request_id: requestId }) },
      );
      this.pendingEvaluations.delete(id);
      return result;
    } catch (error) {
      // Any HTTP answer settles the request; only an unknown outcome keeps the id.
      if (!(error instanceof TransportError)) this.pendingEvaluations.delete(id);
      throw error;
    }
  }

  setDecision(id: string, decision: Decision, expectedRevision: number): Promise<unknown> {
    return this.request(`/api/v1/opportunities/${encodeURIComponent(id)}/decision`, {
      method: "PUT",
      body: JSON.stringify({
        request_id: this.newRequestId(),
        decision,
        expected_revision: expectedRevision,
      }),
    });
  }

  recordApplication(
    id: string,
    sourcePostingId: string,
    appliedAt: string,
    note: string | null,
  ): Promise<unknown> {
    return this.request(
      `/api/v1/opportunities/${encodeURIComponent(id)}/applications/manual`,
      {
        method: "POST",
        body: JSON.stringify({
          request_id: this.newRequestId(),
          source_posting_id: sourcePostingId,
          applied_at: appliedAt,
          note,
        }),
      },
    );
  }

  logout(): Promise<unknown> {
    return this.request("/api/v1/auth/logout", { method: "POST" });
  }
}

export async function authMode(timeoutMs: number = REQUEST_TIMEOUT_MS): Promise<AuthMode> {
  const answer = await send("/api/v1/auth/config", {}, timeoutMs);
  const mode = (answer.payload as { mode?: unknown } | null)?.mode;
  if (!answer.ok || (mode !== "local" && mode !== "oidc")) {
    throw new ApiError(answer.status, "Configuracao de acesso indisponivel");
  }
  return mode;
}
