import { afterEach, describe, expect, it, vi } from "vitest";
import { ApiClient, ApiError, TransportError, authMode } from "./api";

function sequenceIds() {
  let next = 0;
  return () => `request-${++next}`;
}

function bodies(fetchMock: ReturnType<typeof vi.fn>): string[] {
  return fetchMock.mock.calls.map(([, init]) => JSON.parse(String((init as RequestInit).body)).request_id);
}

const ok = () => new Response(JSON.stringify({ created: true }), { status: 200 });

afterEach(() => vi.unstubAllGlobals());

describe("ApiClient transport failures", () => {
  it("reuses the evaluation request id after an unknown outcome", async () => {
    const fetchMock = vi
      .fn()
      .mockRejectedValueOnce(new TypeError("Failed to fetch"))
      .mockResolvedValueOnce(ok())
      .mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const client = new ApiClient("local", "fictitious-token", sequenceIds());

    const failure = await client.evaluate("opportunity-1").catch((error: unknown) => error);
    expect(failure).toBeInstanceOf(TransportError);
    expect((failure as TransportError).outcomeUnknown).toBe(true);
    expect((failure as TransportError).message).toContain("Repetir e seguro");
    await client.evaluate("opportunity-1");
    await client.evaluate("opportunity-1");

    expect(bodies(fetchMock)).toEqual(["request-1", "request-1", "request-2"]);
  });

  it("starts a new evaluation request after any HTTP answer", async () => {
    const fetchMock = vi
      .fn()
      .mockResolvedValueOnce(
        new Response(JSON.stringify({ detail: "operational store is unavailable" }), { status: 503 }),
      )
      .mockResolvedValueOnce(ok());
    vi.stubGlobal("fetch", fetchMock);
    const client = new ApiClient("local", "fictitious-token", sequenceIds());

    await expect(client.evaluate("opportunity-1")).rejects.toBeInstanceOf(ApiError);
    await client.evaluate("opportunity-1");

    expect(bodies(fetchMock)).toEqual(["request-1", "request-2"]);
  });

  it("turns a timeout into an unknown outcome instead of waiting forever", async () => {
    vi.stubGlobal(
      "fetch",
      (_: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(init.signal?.reason));
        }),
    );
    const client = new ApiClient("local", "fictitious-token", sequenceIds(), 20);

    const failure = await client
      .recordApplication("opportunity-1", "posting-1", "2026-11-30T12:00:00Z", "Nota ficticia")
      .catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(TransportError);
    expect((failure as TransportError).outcomeUnknown).toBe(true);
  });

  it("reports a read failure as a plain communication failure", async () => {
    vi.stubGlobal("fetch", vi.fn().mockRejectedValue(new TypeError("Failed to fetch")));
    const client = new ApiClient("local", "fictitious-token");

    const failure = await client.opportunities({ search: "", decision: "", availability: "" }, null).catch(
      (error: unknown) => error,
    );

    expect(failure).toBeInstanceOf(TransportError);
    expect((failure as TransportError).outcomeUnknown).toBe(false);
  });

  it("bounds the bootstrap configuration request with the same timeout", async () => {
    vi.stubGlobal(
      "fetch",
      (_: string, init: RequestInit) =>
        new Promise((_resolve, reject) => {
          init.signal?.addEventListener("abort", () => reject(init.signal?.reason));
        }),
    );

    const failure = await authMode(20).catch((error: unknown) => error);

    expect(failure).toBeInstanceOf(TransportError);
    expect((failure as TransportError).outcomeUnknown).toBe(false);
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
