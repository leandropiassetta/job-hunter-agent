import { describe, expect, it } from "vitest";
import { LAST_VISIT_KEY, createVisit, isNewSince } from "./lastVisit";

function memory(initial: Record<string, string> = {}) {
  const data = new Map(Object.entries(initial));
  let writes = 0;
  return {
    data,
    writes: () => writes,
    getItem: (key: string) => data.get(key) ?? null,
    setItem: (key: string, value: string) => {
      writes += 1;
      data.set(key, value);
    },
  };
}

const NOW = new Date("2026-12-03T18:00:00Z");
const LATER = new Date("2026-12-03T19:00:00Z");

describe("createVisit", () => {
  it("has no previous visit the first time and writes nothing before a successful load", () => {
    const storage = memory();
    const visit = createVisit(storage, NOW);
    expect(visit.previous()).toBeNull();
    expect(storage.writes()).toBe(0);
  });

  it("stores only the cut-off time, once, after the first successful load", () => {
    const storage = memory({ [LAST_VISIT_KEY]: "2026-12-01T10:00:00.000Z" });
    const visit = createVisit(storage, NOW);
    visit.loaded();
    visit.loaded(); // pagination, another list or a remount
    expect(storage.writes()).toBe(1);
    expect([...storage.data.entries()]).toEqual([[LAST_VISIT_KEY, "2026-12-03T18:00:00.000Z"]]);
  });

  it("keeps the previous visit for every list of the page load, even after the write", () => {
    const storage = memory({ [LAST_VISIT_KEY]: "2026-12-01T10:00:00.000Z" });
    const visit = createVisit(storage, NOW);
    visit.loaded();
    // A second list (Salvas, Tenho interesse) or StrictMode reuses the same visit.
    expect(visit.previous()?.toISOString()).toBe("2026-12-01T10:00:00.000Z");
  });

  it("captures the previous visit once, so a later write never moves it", () => {
    const storage = memory({ [LAST_VISIT_KEY]: "2026-12-01T10:00:00.000Z" });
    const visit = createVisit(storage, NOW);
    storage.setItem(LAST_VISIT_KEY, LATER.toISOString()); // another tab
    expect(visit.previous()?.toISOString()).toBe("2026-12-01T10:00:00.000Z");
  });

  it("ignores a malformed marker", () => {
    expect(createVisit(memory({ [LAST_VISIT_KEY]: "garbage" }), NOW).previous()).toBeNull();
  });

  it("works when the browser blocks storage", () => {
    const failing = {
      getItem: () => {
        throw new Error("blocked");
      },
      setItem: () => {
        throw new Error("blocked");
      },
    };
    const visit = createVisit(failing, NOW);
    expect(visit.previous()).toBeNull();
    expect(() => visit.loaded()).not.toThrow();
    expect(createVisit(null, NOW).previous()).toBeNull();
  });
});

describe("isNewSince", () => {
  const previous = new Date("2026-12-01T10:00:00Z");

  it("marks only jobs discovered after the previous visit", () => {
    expect(isNewSince("2026-12-02T09:00:00Z", previous)).toBe(true);
    expect(isNewSince("2026-12-01T10:00:00Z", previous)).toBe(false);
    expect(isNewSince("2026-11-30T09:00:00Z", previous)).toBe(false);
  });

  it("marks nothing without a previous visit or with an unreadable date", () => {
    expect(isNewSince("2026-12-02T09:00:00Z", null)).toBe(false);
    expect(isNewSince("not a date", previous)).toBe(false);
  });
});
