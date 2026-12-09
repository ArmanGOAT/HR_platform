// Live data: calls `load` now, then again `intervalMs` after each answer, and keeps the latest result.
// Used for service health now and for "is my resume processed yet?" later.
import { useEffect, useState } from "react";

import { ApiError } from "../api/client";

// `isDone` (optional): polling stops once it returns true for the latest result (e.g. resume is ready or failed).
export function usePolling<T>(load: () => Promise<T>, intervalMs: number, isDone?: (data: T) => boolean) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let stopped = false; // set when the page is closed, so a late answer does not update a gone page
    let timer: number | undefined;

    async function tick() {
      try {
        const result = await load();
        if (!stopped) {
          setData(result);
          setError(null);
          if (isDone?.(result)) stopped = true; // enough: no more requests
        }
      } catch (exc) {
        if (!stopped) {
          setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
        }
      }
      // The next call is planned only after this one finished, so slow answers never pile up.
      if (!stopped) timer = window.setTimeout(tick, intervalMs);
    }

    tick();
    return () => {
      stopped = true;
      window.clearTimeout(timer);
    };
    // `load` and `isDone` must be stable functions (e.g. api.health), otherwise polling restarts on every render.
  }, [load, intervalMs, isDone]);

  return { data, error, loading: data === null && error === null };
}
