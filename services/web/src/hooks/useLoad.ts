// One-time loading: calls `load` when the page opens (and again when `deps` change), keeps data / error.
import { useEffect, useState } from "react";

import { ApiError } from "../api/client";

export function useLoad<T>(load: () => Promise<T>, deps: unknown[]) {
  const [data, setData] = useState<T | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  useEffect(() => {
    let stopped = false;
    setData(null);
    setError(null);
    load()
      .then((result) => !stopped && setData(result))
      .catch((exc) => !stopped && setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc))));
    return () => {
      stopped = true;
    };
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, deps);

  return { data, error, loading: data === null && error === null };
}
