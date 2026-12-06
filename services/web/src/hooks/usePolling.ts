// Live data: calls `load` now, then again `intervalMs` after each answer, and keeps the latest result.
// Used for service health now and for "is my resume processed yet?" later.
import { useEffect, useState } from "react";

import { ApiError } from "../api/client";

export function usePolling<T>(load: () => Promise<T>, intervalMs: number) {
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
    // `load` must be a stable function (e.g. api.health), otherwise polling restarts on every render.
  }, [load, intervalMs]);

  return { data, error, loading: data === null && error === null };
}
