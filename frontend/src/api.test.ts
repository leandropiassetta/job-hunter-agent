// Validation matrix of the HTTP contract: every operation of the SPA against
// every applicable response class, plus the retry identity invariant.
import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient, ApiError, TransportError, UnauthorizedError, authMode, isOutcomeUnknown } from "./api";
import { REFUSAL_STATUSES } from "./contracts";

type Identity = "request_id" | "content" | "none";

interface Operation {
  name: string;
  mutation: boolean;
  identity: Identity;
  status: 200 | 204;
  valid: unknown;
  /** Value returned on success, when it differs from the body. */
  result?: unknown;
  call: (api: ApiClient, timeoutMs: number) => Promise<unknown>;
}

const summary = {
  opportunity_id: "opportunity-1",
  source_posting_id: "posting-1",
  title: "Vaga Ficticia",
  company: "Empresa Ficticia",
  work_mode: "remote",
  seniority: "mid",
  availability: "open",
  first_discovered_at: "2026-11-30T12:00:00Z",
  overall_score: null,
  decision: "new",
  decision_revision: 0,
  applied: false,
  human_review_required: false,
};
const resume = {
  candidate_name: "Pessoa Ficticia",
  location: { country_code: "BR" },
  experiences: [],
  education: [],
  skills: [],
  languages: [],
};
const preferences = {
  remote_brazil: true,
  hybrid_enabled: true,
  onsite_enabled: true,
  accepted_location_group_ids: [],
  other_locations_require_review: true,
  preferred_job_languages: ["pt-BR"],
  other_job_languages_auto_exclude: false,
  role_targets: [],
  technology_targets: [],
  accepted_seniorities: [],
  accepted_contract_types: [],
};
const job = {
  availability: "open" as const,
  title: "Vaga Ficticia",
  company: "Empresa Ficticia",
  work_mode: "unknown" as const,
  contract_type: "unknown" as const,
  seniority: "unknown" as const,
  description: "Descricao ficticia.",
  requirements: [],
};

const operations: Operation[] = [
  {
    name: "auth config",
    mutation: false,
    identity: "none",
    status: 200,
    valid: { mode: "local" },
    result: "local",
    call: (_api, timeoutMs) => authMode(timeoutMs),
  },
  {
    name: "session",
    mutation: false,
    identity: "none",
    status: 200,
    valid: { user_id: "user-1", display_name: "Pessoa", active_resume_version: null, active_preference_version: null },
    call: (api) => api.session(),
  },
  {
    name: "profile",
    mutation: false,
    identity: "none",
    status: 200,
    valid: { user_id: "user-1", display_name: "Pessoa", resume_version: 1, preference_version: 1, resume, preferences },
    call: (api) => api.profile(),
  },
  {
    name: "opportunity page",
    mutation: false,
    identity: "none",
    status: 200,
    valid: { items: [summary], next_cursor: null },
    call: (api) => api.opportunities({ search: "", decision: "", availability: "" }, null),
  },
  {
    name: "opportunity detail",
    mutation: false,
    identity: "none",
    status: 200,
    valid: {
      opportunity: summary,
      description: "Descricao ficticia.",
      requirements: [],
      score_reasons: [],
      strengths: [],
      transferable_skills: [],
      gaps: [],
      risks: [],
      critical_questions: [],
      review_reasons: [],
      recommended_despite_stack_difference: false,
      applications: [],
    },
    call: (api) => api.opportunity("opportunity-1"),
  },
  {
    name: "profile save",
    mutation: true,
    identity: "content",
    status: 200,
    valid: { user_id: "user-1", resume_version: 1, preference_version: 1, resume_created: true, preference_created: true },
    call: (api) => api.saveProfile({ display_name: null, resume, preferences } as never),
  },
  {
    name: "pasted job",
    mutation: true,
    identity: "content",
    status: 200,
    valid: { opportunity_id: "opportunity-1", source_posting_id: "posting-1", created: true },
    call: (api) => api.importJob({ original_url: null, job }),
  },
  {
    name: "evaluation",
    mutation: true,
    identity: "request_id",
    status: 200,
    valid: { evaluation_id: "evaluation-1", score: 70, priority: "high", recommendation: "recommended", created: true },
    call: (api) => api.evaluate("opportunity-1"),
  },
  {
    name: "decision",
    mutation: true,
    identity: "request_id",
    status: 200,
    valid: { decision: "saved", revision: 1, created: true },
    call: (api) => api.setDecision("opportunity-1", "saved", 0),
  },
  {
    name: "application",
    mutation: true,
    identity: "request_id",
    status: 200,
    valid: { application_id: "application-1", created: true },
    call: (api) => api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota"),
  },
  {
    name: "logout",
    mutation: true,
    identity: "none",
    status: 204,
    valid: null,
    call: (api) => api.logout(),
  },
];

type Expectation = "success" | "contract" | "refusal" | "unauthorized" | "ambiguous";
type Responder = (op: Operation, init: RequestInit) => Promise<Response>;

interface ResponseClass {
  name: string;
  expect: Expectation;
  respond: Responder;
}

const json = (status: number, body: unknown) =>
  Promise.resolve(new Response(body === null ? null : JSON.stringify(body), { status }));
const validResponse: Responder = (op) => json(op.status, op.valid);
const hang: Responder = (_op, init) =>
  new Promise((_resolve, reject) => {
    init.signal?.addEventListener("abort", () => reject(init.signal?.reason));
  });
// Headers arrive and the body stalls; as in browsers, aborting the request
// signal errors the body stream.
const stalledBody: Responder = (op, init) =>
  Promise.resolve(
    new Response(
      new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new TextEncoder().encode("{"));
          init.signal?.addEventListener("abort", () => controller.error(init.signal?.reason));
        },
      }),
      { status: op.status === 204 ? 200 : op.status },
    ),
  );
const brokenBody: Responder = (op) =>
  Promise.resolve(
    new Response(
      new ReadableStream<Uint8Array>({
        start(controller) {
          controller.enqueue(new TextEncoder().encode("{"));
          controller.error(new TypeError("network connection was lost"));
        },
      }),
      { status: op.status === 204 ? 200 : op.status },
    ),
  );

const responseClasses: ResponseClass[] = [
  { name: "valid content", expect: "success", respond: validResponse },
  { name: "syntactically invalid JSON", expect: "contract", respond: (op) => Promise.resolve(new Response("{", { status: op.status === 204 ? 200 : op.status })) },
  { name: "valid JSON with an incompatible structure", expect: "contract", respond: () => json(200, { unexpected: true }) },
  { name: "JSON array instead of an object", expect: "contract", respond: () => json(200, []) },
  { name: "empty body", expect: "contract", respond: () => Promise.resolve(new Response("", { status: 200 })) },
  { name: "unexpected 201", expect: "contract", respond: (op) => json(201, op.valid ?? {}) },
  { name: "unexpected 204 or 200", expect: "contract", respond: (op) => (op.status === 204 ? json(200, {}) : json(204, null)) },
  ...[...REFUSAL_STATUSES]
    .filter((code) => code !== 401)
    .map((code) => ({
      name: `refusal ${code}`,
      expect: "refusal" as const,
      respond: () => json(code, { detail: "fictitious refusal" }),
    })),
  { name: "401", expect: "unauthorized", respond: () => json(401, { detail: "authentication required" }) },
  ...[500, 502, 503, 504, 408, 429].map((code) => ({
    name: `ambiguous ${code}`,
    expect: "ambiguous" as const,
    respond: () =>
      Promise.resolve(new Response("<html>intermediary</html>", { status: code, headers: { "Content-Type": "text/html" } })),
  })),
  { name: "timeout before the answer", expect: "contract", respond: hang },
  { name: "timeout while reading the body", expect: "contract", respond: stalledBody },
  { name: "connection refused", expect: "contract", respond: () => Promise.reject(new TypeError("Failed to fetch")) },
  { name: "connection interrupted in the body", expect: "contract", respond: brokenBody },
  { name: "redirect refused by fetch", expect: "contract", respond: () => Promise.reject(new TypeError("redirect mode is error")) },
];

const TIMEOUT_MS = 20;

function newClient() {
  let next = 0;
  return new ApiClient("local", "fictitious-token", () => `request-${++next}`, TIMEOUT_MS);
}

function stub(...responders: Responder[]) {
  const calls: RequestInit[] = [];
  let index = 0;
  vi.stubGlobal("fetch", (_path: string, init: RequestInit) => {
    calls.push(init);
    const op = current;
    const responder = responders[Math.min(index++, responders.length - 1)];
    if (!op || !responder) throw new Error("test setup");
    return responder(op, init);
  });
  return calls;
}

let current: Operation | null = null;

afterEach(() => {
  vi.unstubAllGlobals();
  current = null;
});

function assertExpectation(op: Operation, expectation: Expectation, outcome: unknown) {
  switch (expectation) {
    case "success":
      expect(outcome).toEqual("result" in op ? op.result : op.valid);
      return;
    case "contract":
      expect(outcome).toBeInstanceOf(TransportError);
      expect(isOutcomeUnknown(outcome)).toBe(op.mutation);
      return;
    case "refusal":
      expect(outcome).toBeInstanceOf(ApiError);
      expect(isOutcomeUnknown(outcome)).toBe(false);
      return;
    case "unauthorized":
      expect(outcome).toBeInstanceOf(UnauthorizedError);
      expect(isOutcomeUnknown(outcome)).toBe(false);
      return;
    case "ambiguous":
      expect(outcome).toBeInstanceOf(ApiError);
      expect(isOutcomeUnknown(outcome)).toBe(op.mutation);
      if (op.mutation) expect((outcome as Error).message).toContain("Repetir e seguro");
      return;
  }
}

const matrix = operations.flatMap((op) => responseClasses.map((rc) => [op.name, rc.name, op, rc] as const));

describe("HTTP contract matrix", () => {
  it.each(matrix)("%s / %s", async (_op, _rc, op, rc) => {
    current = op;
    const calls = stub(rc.respond);
    const outcome = await op.call(newClient(), TIMEOUT_MS).catch((error: unknown) => error);
    assertExpectation(op, rc.expect, outcome);
    expect(calls).toHaveLength(1);
    expect(calls[0]?.redirect).toBe("error");
    expect(calls[0]?.signal).toBeInstanceOf(AbortSignal);
  });
});

const retryMatrix = matrix.filter(([, , op]) => op.identity !== "none");

describe("retry identity after each response class", () => {
  it.each(retryMatrix)("%s / %s", async (_op, _rc, op, rc) => {
    current = op;
    const calls = stub(rc.respond, validResponse, validResponse);
    const api = newClient();
    const first = await op.call(api, TIMEOUT_MS).catch((error: unknown) => error);
    await op.call(api, TIMEOUT_MS);
    await op.call(api, TIMEOUT_MS);
    const bodies = calls.map((init) => String(init.body));

    if (op.identity === "request_id") {
      const ids = bodies.map((body) => JSON.parse(body).request_id as string);
      // The id survives only an unknown outcome and is released by any answer
      // that settles the operation.
      expect(ids[1] === ids[0]).toBe(isOutcomeUnknown(first));
      expect(ids[2]).not.toBe(ids[1]);
    } else {
      // Idempotent by content on the server: every attempt sends the same body.
      expect(new Set(bodies).size).toBe(1);
    }
  });

  it("binds the application request id to the exact payload", async () => {
    current = operations.find((op) => op.name === "application") ?? null;
    const calls = stub(() => Promise.reject(new TypeError("Failed to fetch")), validResponse);
    const api = newClient();
    await api
      .recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota")
      .catch(() => undefined);
    await api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Outra nota");
    const ids = calls.map((init) => JSON.parse(String(init.body)).request_id);
    expect(ids[0]).not.toBe(ids[1]);
  });
});
