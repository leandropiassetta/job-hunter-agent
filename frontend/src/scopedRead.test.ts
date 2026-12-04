/// <reference types="vite/client" />
import { describe, expect, it } from "vitest";
import appSource from "./App.tsx?raw";
import { type ScopedRead, loadScoped, readFor } from "./scopedRead";

interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
  reject: (error: unknown) => void;
}

function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  let reject!: (error: unknown) => void;
  const promise = new Promise<T>((ok, fail) => {
    resolve = ok;
    reject = fail;
  });
  return { promise, resolve, reject };
}

const settle = () => new Promise((resolve) => setTimeout(resolve, 0));

// F22C-005: a render never shows counts of an earlier request or session.
describe("reads scoped to the client and revision that asked for them", () => {
  const first = { name: "cliente A" };
  const second = { name: "cliente B" };

  it("shows nothing while loading, then the value of the same request", async () => {
    let state: ScopedRead<number> | null = null;
    const request = deferred<number>();
    loadScoped(first, 0, request.promise, (next) => (state = next));
    expect(readFor(state, first, 0)).toEqual({ value: null, failed: false });
    request.resolve(7);
    await settle();
    expect(readFor(state, first, 0)).toEqual({ value: 7, failed: false });
  });

  it("hides the previous counts during a reload", async () => {
    let state: ScopedRead<number> | null = null;
    const initial = deferred<number>();
    loadScoped(first, 0, initial.promise, (next) => (state = next));
    initial.resolve(7);
    await settle();
    const reload = deferred<number>();
    loadScoped(first, 1, reload.promise, (next) => (state = next));
    expect(readFor(state, first, 1)).toEqual({ value: null, failed: false });
    reload.resolve(8);
    await settle();
    expect(readFor(state, first, 1)).toEqual({ value: 8, failed: false });
  });

  it("never shows one session's counts to the next, even when they arrive late", async () => {
    let state: ScopedRead<number> | null = null;
    const late = deferred<number>();
    const stopFirst = loadScoped(first, 0, late.promise, (next) => (state = next));
    // Signed out and in again with another principal before the answer.
    stopFirst();
    expect(readFor(state, null, 0)).toEqual({ value: null, failed: false });
    const current = deferred<number>();
    loadScoped(second, 0, current.promise, (next) => (state = next));
    late.resolve(99);
    await settle();
    expect(readFor(state, second, 0)).toEqual({ value: null, failed: false });
    current.resolve(3);
    await settle();
    expect(readFor(state, second, 0)).toEqual({ value: 3, failed: false });
    expect(readFor(state, first, 0)).toEqual({ value: null, failed: false });
  });

  it("marks a failure without keeping an older value", async () => {
    let state: ScopedRead<number> | null = null;
    const initial = deferred<number>();
    loadScoped(first, 0, initial.promise, (next) => (state = next));
    initial.resolve(7);
    await settle();
    const errors: unknown[] = [];
    const reload = deferred<number>();
    loadScoped(first, 1, reload.promise, (next) => (state = next), (error) => errors.push(error));
    reload.reject(new Error("falha ficticia"));
    await settle();
    expect(readFor(state, first, 1)).toEqual({ value: null, failed: true });
    expect(errors).toHaveLength(1);
  });
});

// The App renders the counts only through readFor, keyed by the current client
// and revision (no DOM test environment in this project; see the record).
describe("App wiring", () => {
  it("derives the menu counts and the overview panel from scoped reads only", () => {
    expect(appSource).toMatch(/readFor\(overviewRead, client, countsRevision\)/);
    expect(appSource).toMatch(/readFor\(sourcesRead, client, countsRevision\)/);
    expect(appSource).toMatch(/loadScoped\(\s*client,\s*countsRevision/);
    expect(appSource).not.toMatch(/useState<Overview/);
    expect(appSource).toMatch(/navCount\(item\.view, overview\.value\)/);
  });

  // F22C-005 (call 4): the raw states are never read by the render. Each one
  // appears only in its declaration and in its readFor call; the setters are
  // separate identifiers.
  it("never reads the unscoped states outside readFor", () => {
    expect(appSource.match(/\boverviewRead\b/g)).toHaveLength(2);
    expect(appSource.match(/\bsourcesRead\b/g)).toHaveLength(2);
  });

  it("gives the overview panel exactly the scoped values and flags", () => {
    const panel = /<OverviewPanel\b([^>]*)\/>/.exec(appSource);
    expect(panel).not.toBeNull();
    const props = (panel?.[1] ?? "").replace(/\s+/g, " ").trim();
    expect(props).toBe(
      "overview={overview.value} overviewFailed={overview.failed} " +
        "sources={sources.value?.items ?? null} sourcesFailed={sources.failed} " +
        "knownPreviousVisit={currentVisit().previous() !== null}",
    );
  });
});
