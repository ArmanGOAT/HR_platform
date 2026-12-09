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

export interface Stats {
  resumes: {
    total: number;
    by_status: Record<string, number>;
    by_language: Record<string, number>;
  };
}

// ---- Search ----
export interface Ranker {
  id: string;
  name: string;
  version: string;
  description: string;
}

export interface RankerList {
  default: string;
  items: Ranker[];
}

export interface Highlight {
  chunk_id: string;
  section: Section;
  text: string; // anonymized
  spans: [number, number][]; // [start, end) offsets inside text
}

export interface Evidence {
  requirement: string;
  chunk_id: string;
  text: string;
  similarity: number;
}

export interface SearchResult {
  rank: number;
  resume_id: string;
  score: number; // comparable only within one response
  title: string | null;
  skills: string[];
  experience_years: number | null;
  matched_terms: string[];
  missing_terms: string[];
  highlights: Highlight[];
  evidence: Evidence[] | null;
}

export interface SearchResponse {
  search_id: string;
  ranker: { id: string; version: string };
  took_ms: number;
  total_candidates: number;
  query_terms: string[];
  results: SearchResult[];
}

export interface SearchRequest {
  query: string;
  top_k?: number;
  ranker?: string;
  filters?: { min_experience_years?: number };
}

export type FeedbackLabel = "relevant" | "not_relevant";

// ---- Market radar ----
export interface Forecast {
  year: number;
  share: number;
  low: number; // 80 % interval
  high: number;
  model: string;
  version: string;
  backtest_mae: number;
}

export interface MarketSource {
  id: string;
  kind: string;
  side: "demand" | "supply";
  items: number;
  from: string;
  to: string;
}

export interface MarketOverview {
  updated_at: string;
  quarter: string;
  sources: MarketSource[];
  rising: { skill: string; growth: number; demand: number }[];
  falling: { skill: string; growth: number; demand: number }[];
  shortage: { skill: string; gap_index: number; demand: number; supply: number }[];
  levels: Record<string, number>;
  remote_share: number;
  forecast: {
    year: number;
    rising_roles: { role: string; share: number; low: number; high: number; share_now: number }[];
    rising_skills: { skill: string; share: number; low: number; high: number; share_now: number }[];
  } | null;
}

export interface MarketSkill {
  skill: string;
  demand: number;
  supply: number;
  demand_share: number; // share of all vacancies
  supply_share: number; // share of all resumes
  gap_index: number | null;
  growth: number | null;
}

export interface MarketSkillList {
  quarter: string;
  total: number;
  items: MarketSkill[];
}

export interface YearShare {
  year: number;
  demand: number;
  share: number;
}

export interface MarketSkillDetail {
  skill: string;
  series: { quarter: string; demand: number; supply: number }[];
  yearly: YearShare[];
  forecast: Forecast | null;
  levels: Record<string, number>;
  remote_share: number;
  neighbors: { skill: string; similarity: number }[];
  parser: { model: string; version: string };
}

export interface MarketRole {
  role: string;
  demand: number;
  share: number;
  growth: number;
  yearly: YearShare[];
  forecast: Forecast | null;
}

export interface MarketRoleList {
  updated_at: string;
  items: MarketRole[];
}
