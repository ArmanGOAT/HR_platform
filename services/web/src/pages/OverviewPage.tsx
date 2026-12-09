// Overview: is the platform up? Shows the gateway's /api/health, refreshed every 5 seconds.
// Resume counts (GET /api/stats) join this page once the gateway has that endpoint.
import type { ReactNode } from "react";
import { Link } from "react-router";

import { api } from "../api/client";
import type { ServiceName } from "../api/types";
import { ErrorNote } from "../components/ui";
import { usePolling } from "../hooks/usePolling";

const REFRESH_MS = 5000;

const SERVICES: { key: ServiceName; name: string; role: string }[] = [
  { key: "db", name: "Database", role: "Resumes and their sections" },
  { key: "storage", name: "File storage", role: "Original uploaded files" },
  { key: "queue", name: "Processing queue", role: "Jobs for the resume processor" },
  { key: "search", name: "Search service", role: "Ranks candidates for a query" },
];

type Tone = "green" | "amber" | "red" | "gray";

const DOT: Record<Tone, string> = {
  green: "bg-emerald-500",
  amber: "bg-amber-500",
  red: "bg-red-500",
  gray: "bg-slate-400",
};

const PILL: Record<Tone, string> = {
  green: "bg-emerald-50 text-emerald-700 ring-emerald-600/20 dark:bg-emerald-500/10 dark:text-emerald-300",
  amber: "bg-amber-50 text-amber-800 ring-amber-600/20 dark:bg-amber-500/10 dark:text-amber-300",
  red: "bg-red-50 text-red-700 ring-red-600/20 dark:bg-red-500/10 dark:text-red-300",
  gray: "bg-slate-100 text-slate-600 ring-slate-500/20 dark:bg-slate-800 dark:text-slate-300",
};

function StatusPill({ tone, children }: { tone: Tone; children: ReactNode }) {
  return (
    <span className={`inline-flex items-center gap-2 rounded-full px-3 py-1 text-sm font-medium ring-1 ring-inset ${PILL[tone]}`}>
      <span className={`size-2 rounded-full ${DOT[tone]}`} />
      {children}
    </span>
  );
}

function CountsCard({ title, counts }: { title: string; counts: Record<string, number> }) {
  return (
    <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
      <p className="text-sm text-slate-500">{title}</p>
      <ul className="mt-1 text-sm">
        {Object.entries(counts).map(([name, n]) => (
          <li key={name} className="flex justify-between">
            <span>{name}</span>
            <b>{n}</b>
          </li>
        ))}
      </ul>
    </div>
  );
}

export default function OverviewPage() {
  const { data: health, error, loading } = usePolling(api.health, REFRESH_MS);
  const { data: stats, error: statsError } = usePolling(api.stats, REFRESH_MS);

  // Overall state: the gateway itself unreachable is worse than one service down behind it.
  let overall: { tone: Tone; text: string };
  if (loading) overall = { tone: "gray", text: "Checking…" };
  else if (error) overall = { tone: "red", text: "Gateway unreachable" };
  else if (health?.status === "ok") overall = { tone: "green", text: "All systems operational" };
  else overall = { tone: "amber", text: "Some services are down" };

  return (
    <div className="space-y-10">
      <section>
        <div className="flex flex-wrap items-center justify-between gap-4">
          <div>
            <h1 className="text-2xl font-semibold tracking-tight">Platform status</h1>
            <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
              Live state of the services behind the platform. Refreshes every {REFRESH_MS / 1000} seconds.
            </p>
          </div>
          <StatusPill tone={overall.tone}>{overall.text}</StatusPill>
        </div>

        {error && (
          <p className="mt-4 rounded-lg bg-red-50 px-4 py-3 text-sm text-red-700 dark:bg-red-500/10 dark:text-red-300">
            {error.message}
          </p>
        )}

        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
          {SERVICES.map((service) => {
            const state = health?.services[service.key];
            // "ok" -> up; "error: ConnectionError" -> down, show the reason; no answer at all -> unknown
            const tone: Tone = !health || error ? "gray" : state === "ok" ? "green" : "red";
            const label = tone === "gray" ? "Unknown" : tone === "green" ? "Operational" : "Down";
            const reason = tone === "red" ? state?.replace(/^error:\s*/, "") : null;

            return (
              <div
                key={service.key}
                className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900"
              >
                <div className="flex items-center justify-between gap-2">
                  <h2 className="font-medium">{service.name}</h2>
                  <span className={`size-2.5 rounded-full ${DOT[tone]} ${loading ? "animate-pulse" : ""}`} />
                </div>
                <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">{service.role}</p>
                <p className="mt-3 text-sm font-medium">{label}</p>
                {reason && <p className="mt-0.5 truncate text-xs text-red-600 dark:text-red-400">{reason}</p>}
              </div>
            );
          })}
        </div>

        {health && !error && (
          <p className="mt-3 text-xs text-slate-400 dark:text-slate-500">Gateway v{health.version}</p>
        )}
      </section>

      <section>
        <h2 className="text-lg font-semibold">Resumes</h2>
        {statsError && (
          <div className="mt-3">
            <ErrorNote error={statsError} what="Resume statistics" />
          </div>
        )}
        {stats && (
          <div className="mt-3 grid gap-4 sm:grid-cols-3">
            <div className="rounded-xl border border-slate-200 bg-white p-4 shadow-sm dark:border-slate-800 dark:bg-slate-900">
              <p className="text-sm text-slate-500">Total</p>
              <p className="text-2xl font-semibold">{stats.resumes.total}</p>
            </div>
            <CountsCard title="By status" counts={stats.resumes.by_status} />
            <CountsCard title="By language" counts={stats.resumes.by_language} />
          </div>
        )}
      </section>

      <section className="grid gap-4 md:grid-cols-2">
        <Link
          to="/search"
          className="group rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:border-indigo-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-500/50"
        >
          <p className="text-sm font-medium text-indigo-600 dark:text-indigo-400">For HR</p>
          <h2 className="mt-1 text-lg font-semibold">Find candidates</h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            Paste a job description and get the top 50 candidates, with the evidence from each resume.
          </p>
          <p className="mt-4 text-sm font-medium group-hover:underline">Open search →</p>
        </Link>
        <Link
          to="/upload"
          className="group rounded-xl border border-slate-200 bg-white p-6 shadow-sm transition hover:border-indigo-300 hover:shadow-md dark:border-slate-800 dark:bg-slate-900 dark:hover:border-indigo-500/50"
        >
          <p className="text-sm font-medium text-indigo-600 dark:text-indigo-400">For candidates</p>
          <h2 className="mt-1 text-lg font-semibold">Upload a resume</h2>
          <p className="mt-1 text-sm text-slate-500 dark:text-slate-400">
            PDF, DOCX or a photo. Names, phones and e-mails are removed before HR sees it.
          </p>
          <p className="mt-4 text-sm font-medium group-hover:underline">Upload →</p>
        </Link>
      </section>
    </div>
  );
}
