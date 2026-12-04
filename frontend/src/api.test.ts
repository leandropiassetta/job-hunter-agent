// Validation matrix of the HTTP contract: every operation of the SPA against
// every applicable response class, plus the retry identity invariant.
import { afterEach, describe, expect, it, vi } from "vitest";
import {
  ApiClient,
  ApiError,
  REFUSAL_STATUSES,
  TransportError,
  UnauthorizedError,
  authMode,
  isOutcomeUnknown,
} from "./api";
import { type OperationId, operations as contracts } from "./generated/operations";
import { samples } from "./testing/samples";

type Identity = "request_id" | "content" | "none";

interface Operation {
  name: OperationId;
  mutation: boolean;
  identity: Identity;
  status: number;
  valid: unknown;
  /** Value returned on success, when it differs from the body. */
  result?: unknown;
  call: (api: ApiClient, timeoutMs: number) => Promise<unknown>;
}

const job = {
  title: "Vaga Ficticia",
  company: "Empresa Ficticia",
  description: "Descricao ficticia.",
};

const calls: Record<OperationId, Pick<Operation, "identity" | "call"> & { result?: unknown }> = {
  authentication_configuration: { identity: "none", result: "local", call: (_api, timeoutMs) => authMode(timeoutMs) },
  session: { identity: "none", call: (api) => api.session() },
  get_profile: { identity: "none", call: (api) => api.profile() },
  list_opportunities: {
    identity: "none",
    call: (api) =>
      api.opportunities({ search: "", decision: "", availability: "", recommendation: "", applied: null }, null),
  },
  get_overview: { identity: "none", call: (api) => api.overview(null) },
  list_source_states: { identity: "none", call: (api) => api.sources() },
  list_location_groups: { identity: "none", call: (api) => api.locationGroups() },
  get_opportunity: { identity: "none", call: (api) => api.opportunity("opportunity-1") },
  save_profile: {
    identity: "content",
    call: (api) =>
      api.saveProfile({
        display_name: null,
        resume: { candidate_name: "Pessoa Ficticia", location: { country_code: "BR" } },
        preferences: {},
      }),
  },
  import_pasted_opportunity: { identity: "content", call: (api) => api.importJob({ original_url: null, job }) },
  extract_resume_text: {
    identity: "content",
    call: (api) => api.extractResumeText({ media_type: "application/pdf", content_base64: "JVBERi0=" }),
  },
  evaluate_opportunity: { identity: "request_id", call: (api) => api.evaluate("opportunity-1") },
  set_decision: { identity: "request_id", call: (api) => api.setDecision("opportunity-1", "saved", 0) },
  record_manual_application: {
    identity: "request_id",
    call: (api) => api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota"),
  },
  logout: { identity: "none", call: (api) => api.logout() },
};

// Every operation of the generated contract is exercised.
const operations: Operation[] = (Object.keys(contracts) as OperationId[]).map((name) => ({
  name,
  mutation: !["GET", "HEAD", "OPTIONS"].includes(contracts[name].method),
  status: contracts[name].status,
  valid: samples[name],
  ...calls[name],
}));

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
      expect(outcome).toEqual(op.result !== undefined ? op.result : op.valid);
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
      if (op.mutation) expect((outcome as Error).message).toContain("Repetir é seguro");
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
    current = operations.find((op) => op.name === "record_manual_application") ?? null;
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

describe("22C query parameters", () => {
  function capture(name: OperationId) {
    current = operations.find((op) => op.name === name) ?? null;
    const paths: string[] = [];
    vi.stubGlobal("fetch", (path: string) => {
      paths.push(path);
      return validResponse(current!, {});
    });
    return paths;
  }

  it("sends the fixed list filters only when set", async () => {
    const paths = capture("list_opportunities");
    const api = newClient();
    const base = { search: "", decision: "", availability: "" } as const;
    await api.opportunities({ ...base, recommendation: "recommended", applied: null }, null);
    await api.opportunities({ ...base, recommendation: "", applied: true }, null);
    await api.opportunities({ ...base, recommendation: "", applied: false }, null);
    await api.opportunities({ ...base, recommendation: "", applied: null }, null);
    expect(paths).toEqual([
      "/api/v1/opportunities?recommendation=recommended",
      "/api/v1/opportunities?applied=true",
      "/api/v1/opportunities?applied=false",
      "/api/v1/opportunities",
    ]);
  });

  it("asks for new jobs only with a known previous visit", async () => {
    const paths = capture("get_overview");
    const api = newClient();
    await api.overview(null);
    await api.overview(new Date("2026-12-03T18:25:00Z"));
    expect(paths).toEqual([
      "/api/v1/overview",
      `/api/v1/overview?${new URLSearchParams({ new_since: "2026-12-03T18:25:00.000Z" })}`,
    ]);
  });
});

describe("location text", () => {
  it("shows the country name in Portuguese instead of the ISO code", async () => {
    const { locationText } = await import("./labels");
    expect(locationText({ city: "Florianópolis", region: null, country_code: "BR" })).toBe(
      "Florianópolis, Brasil",
    );
    expect(locationText({ city: null, region: null, country_code: null })).toBe("Local não informado");
    expect(locationText({ city: null, region: "Remote - Brazil", country_code: "BR" })).toBe(
      "Remote - Brazil, Brasil",
    );
  });
});
