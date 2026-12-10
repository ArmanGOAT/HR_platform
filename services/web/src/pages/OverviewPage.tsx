// Overview: KPI tiles (resumes from /api/stats, vacancies from /api/market/overview),
// service status from /api/health (refreshed every 5 seconds) and quick actions.
import { Link } from "react-router";

import { api } from "../api/client";
import type { ServiceName } from "../api/types";
import { ArrowRightIcon, BriefcaseIcon, CheckIcon, FileIcon, GlobeIcon, SearchIcon, UploadIcon } from "../components/icons";
import StatCard from "../components/StatCard";
import { buttonClass, buttonLightClass, ErrorNote, Skeleton } from "../components/ui";
import { useLoad } from "../hooks/useLoad";
import { usePolling } from "../hooks/usePolling";

const REFRESH_MS = 5000;

const SERVICES: { key: ServiceName; name: string }[] = [
  { key: "db", name: "Database" },
  { key: "storage", name: "File storage" },
  { key: "queue", name: "Queue" },
  { key: "search", name: "Search" },
];

type Tone = "green" | "red" | "gray";
const DOT: Record<Tone, string> = { green: "bg-sage", red: "bg-clay", gray: "bg-muted/60" };

export default function OverviewPage() {
  const { data: health, error: healthError } = usePolling(api.health, REFRESH_MS);
  const { data: stats, error: statsError } = usePolling(api.stats, REFRESH_MS);
  const market = useLoad(api.marketOverview, []);

  const vacancies = market.data?.sources.filter((s) => s.side === "demand").reduce((n, s) => n + s.items, 0);
  const num = (x: number | undefined) => (x === undefined ? "–" : x.toLocaleString());

  return (
    <div className="space-y-8">
      <section className="rounded-2xl border border-sage-light bg-gradient-to-br from-sage-tint via-white to-sand/60 px-8 py-12 shadow-sm">
        <h1 className="max-w-2xl text-4xl font-medium tracking-tight text-ink">AI candidate search and IT market radar for Uzbekistan</h1>
        <p className="mt-4 max-w-2xl text-base text-ink/80">Upload resumes, find the best candidates for a vacancy, and see which skills and professions are in demand.</p>
        <div className="mt-8 flex flex-wrap items-center gap-3">
          <Link to="/search" className={`${buttonClass} px-6 py-3 text-base`}><SearchIcon className="size-5" />Find candidates</Link>
          <Link to="/upload" className={`${buttonLightClass} px-6 py-3 text-base`}><UploadIcon className="size-5" />Upload resume</Link>
          <Link to="/market" className="ml-2 inline-flex items-center gap-1 text-sm font-medium text-sage-dark hover:underline">Open market radar <ArrowRightIcon className="size-4" /></Link>
        </div>
      </section>

      <section>
        {statsError && <ErrorNote error={statsError} what="Resume statistics" />}
        <div className="grid grid-cols-2 gap-4 lg:grid-cols-4">
          <StatCard label="Resumes" value={num(stats?.resumes.total)} hint="uploaded in total" icon={<FileIcon className="size-4" />} />
          <StatCard label="Ready" value={num(stats?.resumes.by_status.ready)} hint="processed and searchable" icon={<CheckIcon className="size-4" />} />
          <StatCard label="Languages" value={stats ? String(Object.keys(stats.resumes.by_language).length) : "–"} hint={stats ? Object.keys(stats.resumes.by_language).join(", ") : undefined} icon={<GlobeIcon className="size-4" />} />
          <StatCard label="Vacancies analysed" value={num(vacancies)} hint={market.error ? "market data not available yet" : "in the market radar"} icon={<BriefcaseIcon className="size-4" />} />
        </div>
      </section>

      <p className="flex flex-wrap items-center gap-x-4 gap-y-1 text-xs text-muted/70">
        {!health && !healthError ? <Skeleton className="h-4 w-64" /> : SERVICES.map((s) => {
          const state = health?.services[s.key];
          const tone: Tone = !health || healthError ? "gray" : state === "ok" ? "green" : "red";
          return (
            <span key={s.key} title={tone === "red" ? state : undefined} className="inline-flex items-center gap-1.5">
              <span className={`size-1.5 rounded-full ${DOT[tone]}`} />{s.name}
            </span>
          );
        })}
        {healthError && <span className="text-clay-dark">{healthError.message}</span>}
        {health && <span>Gateway v{health.version}</span>}
      </p>
    </div>
  );
}
