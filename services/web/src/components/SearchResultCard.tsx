// One candidate in the search results: rank, relevance bar, skills, highlighted snippet, feedback buttons.
import { useState } from "react";
import { Link } from "react-router";

import { api, ApiError } from "../api/client";
import type { FeedbackLabel, Highlight, SearchResult } from "../api/types";
import { ArrowRightIcon, ThumbDownIcon, ThumbUpIcon } from "./icons";
import { Card, Pill } from "./ui";

/** Cuts the text at the spans from the API and wraps the spans in <mark>. */
function Snippet({ highlight }: { highlight: Highlight }) {
  const parts: React.ReactNode[] = [];
  let pos = 0;
  const spans = [...highlight.spans].sort((a, b) => a[0] - b[0]);
  for (const [start, end] of spans) {
    if (start < pos) continue; // overlapping span: skip
    parts.push(highlight.text.slice(pos, start));
    parts.push(<mark key={start} className="rounded bg-sage-tint px-0.5 text-ink">{highlight.text.slice(start, end)}</mark>);
    pos = end;
  }
  parts.push(highlight.text.slice(pos));
  return <p className="text-sm leading-relaxed text-ink/80">{parts}</p>;
}

export default function SearchResultCard({ result, searchId, maxScore, index = 0 }: { result: SearchResult; searchId: string; maxScore: number; index?: number }) {
  const [label, setLabel] = useState<FeedbackLabel | null>(null);
  const [error, setError] = useState<ApiError | null>(null);
  const relevance = maxScore > 0 ? Math.max(0, result.score) / maxScore : 0; // 1 = the best result

  async function sendFeedback(value: FeedbackLabel) {
    setError(null);
    try {
      await api.feedback(searchId, result.resume_id, value);
      setLabel(value);
    } catch (exc) {
      setError(exc instanceof ApiError ? exc : new ApiError(0, "unknown_error", String(exc)));
    }
  }

  const thumb = (value: FeedbackLabel, icon: React.ReactNode, title: string, active: string) => (
    <button
      onClick={() => sendFeedback(value)}
      title={title}
      aria-label={title}
      className={`grid size-8 place-items-center rounded-lg border transition-colors ${label === value ? active : "border-line text-muted hover:bg-milk"}`}
    >
      {icon}
    </button>
  );

  return (
    <Card className="fade-in space-y-4" style={{ animationDelay: `${Math.min(index, 8) * 60}ms` }}>
      <div className="flex items-start gap-4">
        <span className="grid size-9 shrink-0 place-items-center rounded-lg bg-sand/40 text-sm font-medium text-ink/80">{result.rank}</span>
        <div className="min-w-0 flex-1">
          <Link to={`/resumes/${result.resume_id}`} className="inline-flex items-center gap-1 font-medium text-ink hover:text-sage-dark">
            {result.title ?? `Resume ${result.resume_id.slice(0, 8)}`}
            <ArrowRightIcon className="size-4" />
          </Link>
          {result.experience_years != null && <p className="text-sm text-muted">{result.experience_years} years of experience</p>}
        </div>
        <div className="w-36 shrink-0 text-right">
          <p className="text-xs text-muted">Relevance <span className="font-medium tabular-nums text-ink/80">{Math.round(relevance * 100)}%</span></p>
          <div className="mt-1.5 h-1.5 rounded-full bg-sand/40">
            <div className="h-full grow-x rounded-full bg-sage" style={{ width: `${relevance * 100}%` }} />
          </div>
        </div>
      </div>

      {(result.matched_terms.length > 0 || result.missing_terms.length > 0) && (
        <div className="flex flex-wrap gap-1.5">
          {result.matched_terms.map((t) => <Pill key={t} tone="green">{t}</Pill>)}
          {result.missing_terms.map((t) => <Pill key={t} tone="outline">{t}</Pill>)}
        </div>
      )}

      {result.highlights.map((h) => (
        <div key={h.chunk_id} className="rounded-lg bg-milk px-3 py-2.5">
          <p className="mb-1 text-xs font-medium uppercase tracking-wide text-muted/70">{h.section}</p>
          <Snippet highlight={h} />
        </div>
      ))}

      {result.evidence && (
        <ul className="space-y-1 text-sm">
          {result.evidence.map((e) => (
            <li key={e.requirement}>
              <b>{e.requirement}</b> ({Math.round(e.similarity * 100)}%): <span className="text-muted">{e.text}</span>
            </li>
          ))}
        </ul>
      )}

      <div className="flex items-center justify-between border-t border-line pt-3">
        <Link to={`/resumes/${result.resume_id}`} className="text-sm font-medium text-sage-dark hover:underline">Open resume card</Link>
        <div className="flex items-center gap-2">
          {error && <span className="text-xs text-muted">Feedback is not available yet.</span>}
          {thumb("relevant", <ThumbUpIcon className="size-4" />, "Relevant", "border-sage bg-sage-tint text-sage-dark")}
          {thumb("not_relevant", <ThumbDownIcon className="size-4" />, "Not relevant", "border-clay bg-clay/10 text-clay-dark")}
        </div>
      </div>
    </Card>
  );
}
