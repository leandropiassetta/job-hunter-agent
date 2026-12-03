// "Nova desde sua última visita" (22B, F22B-005): the browser keeps only the
// time of the previous visit, never a personal datum, a list of jobs or a
// count. One visit exists per page load, outside the components, so list
// switches, remounts and StrictMode reuse the same previous time.
export const LAST_VISIT_KEY = "job-hunter.last-visit";

interface TimeStorage {
  getItem(key: string): string | null;
  setItem(key: string, value: string): void;
}

export interface Visit {
  /** Time of the previous visit, captured once; null when unknown. */
  previous(): Date | null;
  /** Records this visit's cut-off once, after the first successful list load. */
  loaded(): void;
}

export function createVisit(storage: TimeStorage | null, cutoff: Date = new Date()): Visit {
  let previous: Date | null = null;
  try {
    const stored = storage?.getItem(LAST_VISIT_KEY) ?? null;
    const parsed = stored ? new Date(stored) : null;
    previous = parsed && !Number.isNaN(parsed.getTime()) ? parsed : null;
  } catch {
    // Storage blocked by the browser: no previous visit, no badge.
  }
  let recorded = false;
  return {
    previous: () => previous,
    loaded: () => {
      if (recorded || !storage) return;
      recorded = true;
      try {
        storage.setItem(LAST_VISIT_KEY, cutoff.toISOString());
      } catch {
        // Nothing else to do: the badge is a convenience.
      }
    },
  };
}

export function isNewSince(discoveredAt: string, previous: Date | null): boolean {
  if (!previous) return false;
  const discovered = new Date(discoveredAt).getTime();
  return !Number.isNaN(discovered) && discovered > previous.getTime();
}

let pageVisit: Visit | null = null;

/** The visit of this page load, created on first use. */
export function currentVisit(): Visit {
  pageVisit ??= createVisit(safeLocalStorage());
  return pageVisit;
}

function safeLocalStorage(): Storage | null {
  try {
    return typeof window === "undefined" ? null : window.localStorage;
  } catch {
    return null;
  }
}
