// The only place where the UI talks to the gateway. Every call goes to "/api/..." on the same host:
// in Docker nginx forwards it to the gateway (nginx.conf), in development the Vite proxy does (vite.config.ts).
import type {
  ApiErrorBody,
  FeedbackLabel,
  Health,
  MarketOverview,
  MarketRoleList,
  MarketSkillDetail,
  MarketSkillList,
  RankerList,
  ResumeDetail,
  ResumeList,
  SearchRequest,
  SearchResponse,
  Stats,
  UploadResponse,
} from "./types";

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

/** True when the endpoint is not built yet or the service behind it is down: the UI then shows "not available yet". */
export function isUnavailable(error: ApiError): boolean {
  if (error.status === 0 || error.status >= 502) return true;
  if (error.code === "http_error" && [404, 405, 501].includes(error.status)) return true; // route does not exist
  return ["search_unavailable", "market_not_ready", "db_unavailable", "storage_unavailable", "queue_unavailable"].includes(error.code);
}

function postJson<T>(path: string, data: unknown): Promise<T> {
  return request<T>(path, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(data),
  });
}

function query(params: Record<string, string | number | undefined>): string {
  const search = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== "") search.set(key, String(value));
  }
  const text = search.toString();
  return text ? `?${text}` : "";
}

// One function per endpoint. They are module-level constants, so React hooks can rely on them not changing.
export const api = {
  health: () => request<Health>("/health"),
  stats: () => request<Stats>("/stats"),

  uploadResumes: (files: File[]) => {
    const form = new FormData(); // the browser sets the multipart Content-Type itself
    for (const file of files) form.append("files", file);
    form.append("consent", "true");
    return request<UploadResponse>("/resumes", { method: "POST", body: form }, 120_000);
  },
  listResumes: (params: { status?: string; language?: string; limit?: number; offset?: number }) =>
    request<ResumeList>(`/resumes${query(params)}`),
  getResume: (id: string) => request<ResumeDetail>(`/resumes/${id}`),
  deleteResume: (id: string) => request<null>(`/resumes/${id}`, { method: "DELETE" }),

  rankers: () => request<RankerList>("/rankers"),
  search: (data: SearchRequest) => request<SearchResponse>("/search", { method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(data) }, 30_000),
  feedback: (searchId: string, resumeId: string, label: FeedbackLabel) =>
    postJson<{ id: string }>("/feedback", { search_id: searchId, resume_id: resumeId, label }),

  marketOverview: () => request<MarketOverview>("/market/overview"),
  marketSkills: (sort: string) => request<MarketSkillList>(`/market/skills?sort=${sort}&limit=200`),
  marketSkill: (skill: string) => request<MarketSkillDetail>(`/market/skills/${encodeURIComponent(skill)}`),
  marketRoles: () => request<MarketRoleList>("/market/roles"),
};
