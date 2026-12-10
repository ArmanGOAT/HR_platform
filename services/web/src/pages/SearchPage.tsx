// HR search: vacancy text -> POST /api/search -> ranked candidates (see SearchResultCard).
import { useState } from "react";

import { api, ApiError } from "../api/client";
import type { SearchResponse } from "../api/types";
import { SearchIcon } from "../components/icons";
import SearchResultCard from "../components/SearchResultCard";
import { Card, ErrorNote, Skeleton } from "../components/ui";
import { useLoad } from "../hooks/useLoad";

// Click a chip to fill the box with a ready vacancy.
const EXAMPLES = [
  { label: "Python backend", text: "Python backend developer, 3+ years of experience. Django or FastAPI, PostgreSQL, Docker, REST APIs, Git." },
  { label: "Frontend React", text: "Frontend developer with React and TypeScript, 2+ years. HTML, CSS, Tailwind, REST APIs, testing with Jest." },
  { label: "Data scientist", text: "Junior data scientist: Python, pandas, scikit-learn, SQL, basic machine learning and statistics." },
  { label: "DevOps", text: "DevOps engineer: Linux, Docker, Kubernetes, CI/CD, Terraform, AWS, monitoring with Grafana." },
];

function ResultSkeletons() {
  return (
    <div className="space-y-4">
      {[0, 1, 2].map((i) => (
        <Card key={i} className="space-y-3">
          <Skeleton className="h-5 w-1/3" />
          <Skeleton className="h-4 w-2/3" />
          <Skeleton className="h-12 w-full" />
        </Card>
      ))}
    </div>
  );
}

export default function SearchPage() {
  const rankers = useLoad(api.rankers, []);
  const [query, setQuery] = useState("");
  const [ranker, setRanker] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<ApiError | null>(null);
  const [response, setResponse] = useState<SearchResponse | null>(null);

  const activeRanker = ranker || rankers.data?.default;

  async function run() {
    setLoading(true);
    setError(null);
    try {
      setResponse(await api.search({ query, top_k: 50, ranker: activeRanker }));
    } catch (exc) {
      setResponse(null);
      setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    } finally {
      setLoading(false);
    }
  }

  const maxScore = response ? Math.max(...response.results.map((r) => r.score), 0) : 0;
  const searched = loading || response !== null || error !== null; // false = the centred "Google" start screen
  const canSearch = !loading && query.trim() !== "";

  // Ctrl/Cmd+Enter searches from the keyboard.
  function onKeyDown(e: React.KeyboardEvent) {
    if (e.key === "Enter" && (e.ctrlKey || e.metaKey) && canSearch) run();
  }

  const rankerList = rankers.data?.items ?? [];

  return (
    <div className={`transition-all duration-500 ${searched ? "pt-0" : "pt-[12vh]"}`}>
      {!searched && (
        <div className="mb-8 text-center">
          <h1 className="text-4xl font-medium tracking-tight text-ink">Find the right candidates</h1>
          <p className="mt-2 text-sm text-muted">Paste a vacancy and get the 50 most relevant resumes. Only anonymized text is shown.</p>
        </div>
      )}

      <div className={`mx-auto transition-all duration-500 ${searched ? "max-w-none" : "max-w-3xl"}`}>
        <div className="relative rounded-3xl border border-line bg-white shadow-lg shadow-ink/5 focus-within:border-sage-light">
          <textarea
            value={query}
            onChange={(e) => setQuery(e.target.value)}
            onKeyDown={onKeyDown}
            rows={searched ? 2 : 4}
            maxLength={20000}
            placeholder="Describe the vacancy: role, skills, years of experience…"
            className={`w-full resize-none rounded-3xl bg-transparent px-5 pb-4 pt-4 pr-16 text-base text-ink placeholder:text-muted/70 focus:outline-none ${searched ? "min-h-16 focus:h-36" : ""} transition-all`}
          />
          <button
            onClick={run}
            disabled={!canSearch}
            title="Search (Ctrl/Cmd+Enter)"
            aria-label="Search"
            className="absolute bottom-3 right-3 grid size-10 place-items-center rounded-full bg-sage text-white shadow-sm transition-colors hover:bg-sage-dark disabled:cursor-not-allowed disabled:opacity-40"
          >
            <SearchIcon className="size-5" />
          </button>
        </div>

        {!searched && (
          <div className="mt-5 flex flex-wrap items-center justify-center gap-2 text-sm">
            {EXAMPLES.map((e) => (
              <button key={e.label} onClick={() => setQuery(e.text)} className="rounded-full border border-line bg-white px-3 py-1 text-ink/80 transition-colors hover:border-sage-light hover:bg-sage-tint hover:text-sage-dark">
                {e.label}
              </button>
            ))}
          </div>
        )}

        <div className={`mt-4 flex flex-col gap-1.5 ${searched ? "items-start" : "items-center"}`}>
          {rankerList.length > 0 && (
            <div className="inline-flex rounded-lg bg-sand/40 p-1">
              {rankerList.map((r) => (
                <button
                  key={r.id}
                  onClick={() => setRanker(r.id)}
                  className={`rounded-md px-3 py-1.5 text-sm font-medium transition-colors ${activeRanker === r.id ? "bg-white text-sage-dark shadow-sm" : "text-ink/80 hover:text-ink"}`}
                >
                  {r.name.split(" (")[0]}
                </button>
              ))}
            </div>
          )}
          {rankers.error && <span className="text-sm text-muted">Ranker list is not available yet, the default is used.</span>}
          <p className="text-xs text-muted">{rankerList.find((r) => r.id === activeRanker)?.description}</p>
        </div>
      </div>

      {searched && (
        <div className="mt-8 space-y-4">
          {loading && <ResultSkeletons />}
          {error && <ErrorNote error={error} what="Search" />}
          {!loading && response && (
            <>
              <div className="flex flex-wrap items-center gap-x-3 gap-y-1 text-sm text-muted">
                <span className="font-medium text-ink">{response.results.length} candidates</span>
                <span>of {response.total_candidates}</span>
                <span>·</span>
                <span>ranker {response.ranker.id} v{response.ranker.version}</span>
                <span>·</span>
                <span>{response.took_ms} ms</span>
              </div>
              {response.results.length === 0 && (
                <Card className="py-10 text-center text-sm text-muted">No matching candidates. Try a shorter vacancy or another ranker.</Card>
              )}
              {response.results.map((r, i) => <SearchResultCard key={r.resume_id} index={i} result={r} searchId={response.search_id} maxScore={maxScore} />)}
            </>
          )}
        </div>
      )}
    </div>
  );
}
