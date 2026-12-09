// HR search: vacancy text -> POST /api/search -> ranked candidates with matched / missing terms,
// highlighted snippets and relevant / not relevant buttons (POST /api/feedback).
import { useState } from "react";
import { Link } from "react-router";

import { api, ApiError } from "../api/client";
import type { FeedbackLabel, Highlight, SearchResponse, SearchResult } from "../api/types";
import { buttonClass, Card, ErrorNote, inputClass, Loading, PageTitle, Pill } from "../components/ui";
import { useLoad } from "../hooks/useLoad";

/** Cuts the text at the spans from the API and wraps the spans in <mark>. */
function Snippet({ highlight }: { highlight: Highlight }) {
  const parts: React.ReactNode[] = [];
  let pos = 0;
  const spans = [...highlight.spans].sort((a, b) => a[0] - b[0]);
  for (const [start, end] of spans) {
    if (start < pos) continue; // overlapping span: skip
    parts.push(highlight.text.slice(pos, start));
    parts.push(
      <mark key={start} className="rounded bg-yellow-200 px-0.5 dark:bg-yellow-500/30 dark:text-inherit">
        {highlight.text.slice(start, end)}
      </mark>,
    );
    pos = end;
  }
  parts.push(highlight.text.slice(pos));
  return <p className="text-sm">{parts}</p>;
}

function ResultCard({ result, searchId }: { result: SearchResult; searchId: string }) {
  const [label, setLabel] = useState<FeedbackLabel | null>(null);
  const [error, setError] = useState<ApiError | null>(null);

  async function sendFeedback(value: FeedbackLabel) {
    setError(null);
    try {
      await api.feedback(searchId, result.resume_id, value);
      setLabel(value);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    }
  }

  const btn = (value: FeedbackLabel, text: string, active: string) => (
    <button
      onClick={() => sendFeedback(value)}
      className={`rounded-md border px-3 py-1 text-sm font-medium ${
        label === value ? active : "border-slate-300 hover:bg-slate-100 dark:border-slate-700 dark:hover:bg-slate-800"
      }`}
    >
      {text}
    </button>
  );

  return (
    <Card className="space-y-3">
      <div className="flex flex-wrap items-baseline justify-between gap-2">
        <div>
          <span className="mr-2 text-slate-400">#{result.rank}</span>
          <Link to={`/resumes/${result.resume_id}`} className="font-medium text-indigo-600 hover:underline dark:text-indigo-400">
            {result.title ?? `Resume ${result.resume_id.slice(0, 8)}`}
          </Link>
          {result.experience_years != null && (
            <span className="ml-2 text-sm text-slate-500">{result.experience_years} y experience</span>
          )}
        </div>
        <span className="text-sm text-slate-500">score {result.score.toFixed(2)}</span>
      </div>

      <div className="flex flex-wrap gap-1.5">
        {result.matched_terms.map((t) => <Pill key={t} tone="green">{t}</Pill>)}
        {result.missing_terms.map((t) => <Pill key={t} tone="gray">{t}</Pill>)}
      </div>

      {result.highlights.map((h) => (
        <div key={h.chunk_id} className="border-l-2 border-slate-200 pl-3 dark:border-slate-700">
          <p className="text-xs uppercase text-slate-400">{h.section}</p>
          <Snippet highlight={h} />
        </div>
      ))}

      {result.evidence && (
        <ul className="space-y-1 text-sm">
          {result.evidence.map((e) => (
            <li key={e.requirement}>
              <b>{e.requirement}</b> ({Math.round(e.similarity * 100)}%): <span className="text-slate-500">{e.text}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="flex flex-wrap items-center gap-2">
        {btn("relevant", "Relevant", "border-emerald-600 bg-emerald-50 text-emerald-700 dark:bg-emerald-500/10 dark:text-emerald-300")}
        {btn("not_relevant", "Not relevant", "border-red-600 bg-red-50 text-red-700 dark:bg-red-500/10 dark:text-red-300")}
        {error && <span className="text-sm text-slate-500">Feedback is not available yet.</span>}
      </div>
    </Card>
  );
}

export default function SearchPage() {
  const rankers = useLoad(api.rankers, []);
  const [query, setQuery] = useState("");
  const [ranker, setRanker] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [response, setResponse] = useState<SearchResponse | null>(null);

  async function run() {
    setLoading(true);
    setError(null);
    try {
      setResponse(await api.search({ query, top_k: 50, ranker: ranker || rankers.data?.default }));
    } catch (exc) {
      setResponse(null);
      setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div>
      <PageTitle title="Search candidates" subtitle="Paste a job description and get the 50 most relevant candidates. Only anonymized text is shown." />

      <Card className="space-y-3">
        <textarea
          value={query}
          onChange={(e) => setQuery(e.target.value)}
          rows={6}
          maxLength={20000}
          placeholder="Python backend developer, 3+ years, Django, PostgreSQL, Docker…"
          className={`${inputClass} w-full`}
        />
        <div className="flex flex-wrap items-center gap-3">
          {rankers.data && (
            <select className={inputClass} value={ranker || rankers.data.default} onChange={(e) => setRanker(e.target.value)}>
              {rankers.data.items.map((r) => <option key={r.id} value={r.id}>{r.name}</option>)}
            </select>
          )}
          {rankers.error && <span className="text-sm text-slate-500">Ranker list is not available yet, the default is used.</span>}
          <button className={buttonClass} disabled={loading || query.trim() === ""} onClick={run}>
            {loading ? "Searching…" : "Search"}
          </button>
        </div>
      </Card>

      <div className="mt-6 space-y-4">
        {loading && <Loading />}
        {error && <ErrorNote error={error} what="Search" />}
        {response && (
          <>
            <p className="text-sm text-slate-500">
              {response.results.length} of {response.total_candidates} candidates · ranker {response.ranker.id} v{response.ranker.version} · {response.took_ms} ms
            </p>
            {response.results.length === 0 && <p className="text-sm">No matching candidates.</p>}
            {response.results.map((r) => <ResultCard key={r.resume_id} result={r} searchId={response.search_id} />)}
          </>
        )}
      </div>
    </div>
  );
}
