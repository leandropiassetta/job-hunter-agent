import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient, ApiError, TransportError, authMode, isOutcomeUnknown } from "./api";

function sequenceIds() {
  let next = 0;
  return () => `request-${++next}`;
}

function requestIds(fetchMock: ReturnType<typeof vi.fn>): string[] {
  return fetchMock.mock.calls.map(
    ([, init]) => JSON.parse(String((init as RequestInit).body)).request_id,
  );
}

const ok = () => new Response(JSON.stringify({ created: true }), { status: 200 });
const status = (code: number, detail = "fictitious failure") =>
  new Response(JSON.stringify({ detail }), { status: code });

function hangingFetch(_: string, init: RequestInit): Promise<Response> {
  return new Promise((_resolve, reject) => {
    init.signal?.addEventListener("abort", () => reject(init.signal?.reason));
  });
}

// Headers arrive, the body never ends; as in browsers, aborting the request
// signal errors the body stream.
function hangingBodyFetch(_: string, init: RequestInit): Promise<Response> {
  const body = new ReadableStream<Uint8Array>({
    start(controller) {
      controller.enqueue(new TextEncoder().encode('{"created":'));
      init.signal?.addEventListener("abort", () => controller.error(init.signal?.reason));
    },
  });
  return Promise.resolve(new Response(body, { status: 200 }));
}

const client = (timeoutMs?: number) =>
  new ApiClient("local", "fictitious-token", sequenceIds(), timeoutMs);

afterEach(() => vi.unstubAllGlobals());

describe("unknown outcomes keep the request id for a safe retry", () => {
  it.each([
    ["network failure", () => Promise.reject(new TypeError("Failed to fetch"))],
    ["502 from an intermediary", () => Promise.resolve(status(502, "Bad Gateway"))],
    ["504 from an intermediary", () => Promise.resolve(status(504, "Gateway Timeout"))],
    ["503 around the commit", () => Promise.resolve(status(503, "operational store is unavailable"))],
    ["2xx with a malformed body", () => Promise.resolve(new Response('{"created":', { status: 200 }))],
    ["2xx with an empty body", () => Promise.resolve(new Response("", { status: 200 }))],
  ])("evaluation after %s", async (_name, first) => {
    const fetchMock = vi.fn().mockImplementationOnce(first).mockResolvedValueOnce(ok()).mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const api = client();

    const failure = await api.evaluate("opportunity-1").catch((error: unknown) => error);
    expect(isOutcomeUnknown(failure)).toBe(true);
    expect((failure as Error).message).toContain("Repetir e seguro");
    await api.evaluate("opportunity-1");
    await api.evaluate("opportunity-1");

    expect(requestIds(fetchMock)).toEqual(["request-1", "request-1", "request-2"]);
  });

  it("reuses the decision request id after a 504", async () => {
    const fetchMock = vi.fn().mockResolvedValueOnce(status(504)).mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const api = client();

    await expect(api.setDecision("opportunity-1", "interested", 0)).rejects.toBeInstanceOf(ApiError);
    await api.setDecision("opportunity-1", "interested", 0);

    expect(requestIds(fetchMock)).toEqual(["request-1", "request-1"]);
  });

  it("binds the application request id to the exact payload", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(ok())
      .mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const api = client();

    await expect(
      api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota"),
    ).rejects.toBeInstanceOf(TransportError);
    await api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota");
    await api.recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Outra nota");

    expect(requestIds(fetchMock)).toEqual(["request-1", "request-1", "request-2"]);
  });
});

describe("definitive answers settle the request", () => {
  it.each([409, 422])("starts a new request id after a %i", async (code) => {
    const fetchMock = vi.fn().mockResolvedValueOnce(status(code)).mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const api = client();

    const failure = await api.evaluate("opportunity-1").catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(ApiError);
    expect(isOutcomeUnknown(failure)).toBe(false);
    expect((failure as Error).message).not.toContain("desconhecido");
    await api.evaluate("opportunity-1");

    expect(requestIds(fetchMock)).toEqual(["request-1", "request-2"]);
  });

  it("reports a read 5xx without claiming an unknown outcome", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(status(502, "Bad Gateway")));
    const failure = await client()
      .opportunities({ search: "", decision: "", availability: "" }, null)
      .catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(ApiError);
    expect(isOutcomeUnknown(failure)).toBe(false);
  });
});

describe("timeouts", () => {
  it("bounds a request that never answers", async () => {
    vi.stubGlobal("fetch", hangingFetch);
    const failure = await client(20)
      .recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", null)
      .catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(TransportError);
    expect(isOutcomeUnknown(failure)).toBe(true);
  });

  it("bounds a body that never finishes", async () => {
    vi.stubGlobal("fetch", hangingBodyFetch);
    const failure = await client(20).evaluate("opportunity-1").catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(TransportError);
    expect(isOutcomeUnknown(failure)).toBe(true);
  });

  it("reports a read failure as a plain communication failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const failure = await client()
      .opportunities({ search: "", decision: "", availability: "" }, null)
      .catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(TransportError);
    expect(isOutcomeUnknown(failure)).toBe(false);
  });

  it("bounds the bootstrap configuration request with the same timeout", async () => {
    vi.stubGlobal("fetch", hangingFetch);
    const failure = await authMode(20).catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(TransportError);
    expect(isOutcomeUnknown(failure)).toBe(false);
  });

  it("bounds the bootstrap body with the same timeout", async () => {
    vi.stubGlobal("fetch", hangingBodyFetch);
    await expect(authMode(20)).rejects.toBeInstanceOf(TransportError);
  });

  it("rejects an invalid bootstrap configuration", async () => {
    vi.stubGlobal("fetch", vi.fn().mockResolvedValue(new Response("{}", { status: 200 })));
    await expect(authMode()).rejects.toBeInstanceOf(ApiError);
    vi.stubGlobal(
      "fetch",
      vi.fn().mockResolvedValue(new Response(JSON.stringify({ mode: "oidc" }), { status: 200 })),
    );
    await expect(authMode()).resolves.toBe("oidc");
  });
});
