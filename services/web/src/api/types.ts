// Shapes of the gateway's answers, copied from docs/API.md. When the contract changes, change it here too:
// TypeScript then shows every place in the UI that has to be updated.

export type ResumeStatus = "queued" | "processing" | "ready" | "failed";
export type Language = "en" | "ru" | "uz" | "unknown";
export type Section = "summary" | "experience" | "project" | "education" | "skills" | "other";

export interface ApiErrorBody {
  code: string; // e.g. "unsupported_file_type"
  message: string; // human-readable, safe to show
}

export interface Resume {
  id: string; // sha256 hex of the file (64 chars)
  source: "upload" | "telegram";
  status: ResumeStatus;
  error: string | null; // set when status = "failed"
  language: Language | null; // null until processed
  supported: boolean; // MVP: only "en" is searchable
  ocr_used: boolean | null;
  pages: number | null;
  title: string | null; // detected headline, e.g. "Junior Data Scientist"
  skills: string[];
  experience_years: number | null;
  uploaded_at: string; // ISO 8601, UTC
  processed_at: string | null;
}

export interface Chunk {
  id: string; // "<resume_id>:<n>"
  section: Section;
  text: string; // anonymized
}

export interface ResumeDetail extends Resume {
  text: string; // all chunks joined; "" until processed
  chunks: Chunk[];
}

export interface ResumeList {
  total: number;
  items: Resume[];
}

/** One result per uploaded file: either id/status/duplicate or error is set. */
export interface UploadItem {
  id?: string;
  status?: ResumeStatus;
  duplicate?: boolean;
  error?: ApiErrorBody;
}

export interface UploadResponse {
  items: UploadItem[];
}

export type ServiceName = "db" | "storage" | "queue" | "search";

export interface Health {
  status: "ok" | "degraded";
  version: string; // gateway version
  services: Record<ServiceName, string>; // "ok" or "error: <reason>"
}
