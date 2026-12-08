// The only place where the UI talks to the gateway. Every call goes to "/api/..." on the same host:
// in Docker nginx forwards it to the gateway (nginx.conf), in development the Vite proxy does (vite.config.ts).
import type { ApiErrorBody, Health } from "./types";

/** An error the UI can show: the gateway's {"error": {code, message}} or a network problem. */
export class ApiError extends Error {
  readonly status: number; // HTTP status; 0 when the server could not be reached at all
  readonly code: string; // machine-readable, see docs/API.md "Errors"

  constructor(status: number, code: string, message: string) {
    super(message);
    this.status = status;
    this.code = code;
  }
}

// A request with no answer after this time fails instead of leaving the page waiting forever.
// Long operations (file upload) pass their own, longer timeout.
const DEFAULT_TIMEOUT_MS = 10_000;

async function request<T>(path: string, init: RequestInit = {}, timeoutMs = DEFAULT_TIMEOUT_MS): Promise<T> {
  let response: Response;
  try {
    response = await fetch(`/api${path}`, { ...init, signal: AbortSignal.timeout(timeoutMs) });
  } catch (exc) {
    if (exc instanceof DOMException && exc.name === "TimeoutError") {
      throw new ApiError(0, "timeout", "The server did not answer in time.");
    }
    throw new ApiError(0, "network_error", "Cannot reach the server. Is it running?");
  }

  // Not every answer is JSON: nginx error pages (502, 504) are HTML. Then body is null.
  const body: unknown = await response.json().catch(() => null);
  if (!response.ok) {
    const error = (body as { error?: Partial<ApiErrorBody> } | null)?.error;
    if (error?.code && error.message) {
      throw new ApiError(response.status, error.code, error.message);
    }
    // No error body: the answer came from nginx, not the gateway (502/504 = gateway down or too slow).
    if (response.status === 502 || response.status === 504) {
      throw new ApiError(response.status, "gateway_unreachable", "The API is not reachable right now. Try again in a moment.");
    }
    throw new ApiError(response.status, "http_error", `The server answered with status ${response.status}.`);
  }
  return body as T;
}

// One function per endpoint. They are module-level constants, so React hooks can rely on them not changing.
export const api = {
  health: () => request<Health>("/health"),
};
