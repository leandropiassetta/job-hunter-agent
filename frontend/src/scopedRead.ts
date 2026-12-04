// Reads bound to the client (principal) and revision that asked for them
// (F22C-005). A render shows a value only when it belongs to the current
// client and revision: during a reload, after a failure and after a session
// change it shows nothing, never an older or another user's count.

export interface ScopedRead<T> {
  owner: object;
  revision: number;
  value: T | null;
  failed: boolean;
}

/**
 * Starts one read and commits its outcome with the owner and revision that
 * started it. The returned function stops it: a late answer is then dropped.
 */
export function loadScoped<T>(
  owner: object,
  revision: number,
  request: Promise<T>,
  commit: (state: ScopedRead<T>) => void,
  onError?: (error: unknown) => void,
): () => void {
  let active = true;
  request.then(
    (value) => {
      if (active) commit({ owner, revision, value, failed: false });
    },
    (error: unknown) => {
      if (!active) return;
      commit({ owner, revision, value: null, failed: true });
      onError?.(error);
    },
  );
  return () => {
    active = false;
  };
}

/** What the current client and revision may show; nothing while unknown. */
export function readFor<T>(
  state: ScopedRead<T> | null,
  owner: object | null,
  revision: number,
): { value: T | null; failed: boolean } {
  if (state === null || owner === null || state.owner !== owner || state.revision !== revision) {
    return { value: null, failed: false };
  }
  return { value: state.value, failed: state.failed };
}
