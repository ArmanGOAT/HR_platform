// Market radar: roles forecast (hero), skills on the rise, hard to hire, all skills (hidden behind a toggle), sources line.
// Every block loads on its own, so one missing endpoint does not break the others.
import { useState } from "react";

import { api } from "../api/client";
import { HBars, ROLE_COLORS, RolesTrendChart, ShareLineChart } from "../components/charts";
import { buttonLightClass, Card, ErrorNote, Loading, PageTitle, Pill } from "../components/ui";
import type { MarketRole } from "../api/types";
import { useLoad } from "../hooks/useLoad";

const pct = (x: number) => `${(x * 100).toFixed(0)}%`;
const signed = (x: number) => `${x > 0 ? "+" : ""}${(x * 100).toFixed(0)}%`;

const periodLabel = (p: string) => (/^\d{4}$/.test(p) ? `Year ${p}` : `Quarter ${p}`);

function Hero() {
  const { data, error, loading } = useLoad(api.marketRoles, []);
  const [active, setActive] = useState<string | null>(null);
  if (error) return <ErrorNote error={error} what="The roles chart" />;
  if (loading || !data) return <Loading />;

  // top 6 professions by latest share ("other" is not a profession)
  const roles = data.items.filter((r) => r.role !== "other").slice(0, 6);
  const ranked = roles.map((r, i) => ({ r, color: ROLE_COLORS[i] })).sort((a, b) => (b.r.forecast?.share ?? -1) - (a.r.forecast?.share ?? -1));

  const arrow = (r: MarketRole) => {
    const last = r.yearly[r.yearly.length - 1]?.share ?? 0;
    const d = (r.forecast?.share ?? last) - last;
    return Math.abs(d) < 0.0005 ? { sign: "→", cls: "text-muted" } : d > 0 ? { sign: "▲", cls: "text-sage-dark" } : { sign: "▼", cls: "text-clay-dark" };
  };

  return (
    <Card className="p-7">
      <h2 className="text-lg font-medium">Which professions will be in demand in 2027</h2>
      <p className="mb-4 text-sm text-muted">Share of vacancies by year. Dashed: forecast with an 80% interval (shaded).</p>
      <div className="grid gap-6 lg:grid-cols-[2fr_1fr]">
        <div>
          <RolesTrendChart roles={roles} active={active} onActive={setActive} />
          <div className="mt-2 flex flex-wrap gap-x-4 gap-y-1 text-sm">
            {roles.map((r, i) => (
              <button key={r.role} onMouseEnter={() => setActive(r.role)} onMouseLeave={() => setActive(null)} onClick={() => setActive(active === r.role ? null : r.role)} className="flex items-center gap-1.5">
                <span className="h-2.5 w-2.5 rounded-full" style={{ background: ROLE_COLORS[i] }} />
                <span className={active && active !== r.role ? "text-muted/70" : ""}>{r.role}</span>
              </button>
            ))}
          </div>
        </div>
        <div>
          <h3 className="mb-2 text-sm font-medium">Forecast 2027</h3>
          <ul className="divide-y divide-line text-sm">
            {ranked.map(({ r, color }) => (
              <li key={r.role} onMouseEnter={() => setActive(r.role)} onMouseLeave={() => setActive(null)} className="flex items-center gap-2 py-2">
                <span className="h-2.5 w-2.5 shrink-0 rounded-full" style={{ background: color }} />
                <span className="flex-1 font-medium">{r.role}</span>
                {r.forecast ? (
                  <>
                    <span className="tabular-nums">{pct(r.forecast.share)}</span>
                    <span className="text-xs tabular-nums text-muted">{pct(r.forecast.low)}–{pct(r.forecast.high)}</span>
                    <span className={arrow(r).cls}>{arrow(r).sign}</span>
                  </>
                ) : (
                  <span className="text-xs text-muted">too little data</span>
                )}
              </li>
            ))}
          </ul>
          <p className="mt-2 text-xs text-muted">Arrow: forecast against {roles[0]?.yearly.at(-1)?.year}. The chosen model (naive) keeps the last share; the band is the 80% interval from past errors.</p>
        </div>
      </div>
    </Card>
  );
}

// Two small cards: the five fastest growing skills and the five hardest to hire.
function Highlights() {
  const { data, error, loading } = useLoad(api.marketOverview, []);
  if (error) return <ErrorNote error={error} what="The market radar" />;
  if (loading || !data) return <Loading />;

  const rising = [...data.rising].sort((a, b) => b.growth - a.growth).slice(0, 5).map((s) => ({ label: s.skill, value: s.growth, text: signed(s.growth) }));
  const hard = [...data.shortage].sort((a, b) => b.gap_index - a.gap_index).slice(0, 5).map((s) => ({ label: s.skill, value: s.gap_index, text: s.gap_index.toFixed(2) }));

  return (
    <div className="grid gap-6 md:grid-cols-2">
      <Card>
        <h3 className="mb-1 text-base font-medium">Skills on the rise</h3>
        <p className="mb-5 text-sm text-muted">Growth of demand against the previous period.</p>
        <HBars rows={rising} />
      </Card>
      <Card>
        <h3 className="mb-1 text-base font-medium">Hard to hire</h3>
        <p className="mb-5 text-sm text-muted">Gap index above 1 means fewer candidates than vacancies.</p>
        <HBars rows={hard} color="bg-clay" />
      </Card>
    </div>
  );
}

// One small muted line at the bottom.
function SourcesLine() {
  const { data } = useLoad(api.marketOverview, []);
  if (!data) return null;
  const of = (side: string) => data.sources.filter((s) => s.side === side);
  const sum = (side: string) => of(side).reduce((n, s) => n + s.items, 0);
  return (
    <p className="text-xs text-muted">
      Sources: {of("demand").length} Telegram channels ({sum("demand").toLocaleString()} vacancies),{" "}
      {sum("supply").toLocaleString()} resumes, {of("context").length} open datasets.
    </p>
  );
}

function Header() {
  const { data } = useLoad(api.marketOverview, []);
  const when = data ? `${periodLabel(data.quarter)} · updated ${data.updated_at.slice(0, 10)}` : undefined;
  return (
    <PageTitle
      title="Market radar"
      subtitle="Demand and supply of skills in the Uzbek IT market."
      actions={when && <Pill tone="blue">{when}</Pill>}
    />
  );
}

type SortKey = "demand" | "growth" | "gap";

const COLUMNS: { key: SortKey | "skill" | "supply"; label: string; sortable: boolean }[] = [
  { key: "skill", label: "Skill", sortable: false },
  { key: "demand", label: "Demand", sortable: true },
  { key: "supply", label: "Supply", sortable: false },
  { key: "growth", label: "Growth", sortable: true },
  { key: "gap", label: "Gap index", sortable: true },
];

function SkillDetail({ skill }: { skill: string }) {
  const { data, error, loading } = useLoad(() => api.marketSkill(skill), [skill]);
  if (error) return <ErrorNote error={error} what={`Details of ${skill}`} />;
  if (loading || !data) return <Loading />;
  const f = data.forecast;
  return (
    <Card className="space-y-3">
      <h3 className="font-medium">{data.skill}: share of vacancies by year</h3>
      <ShareLineChart yearly={data.yearly} forecast={f} />
      <p className="text-xs text-muted">
        {f
          ? `Dashed: forecast for ${f.year} with an 80% interval (${f.model} ${f.version}, mean error on the last check ${(f.backtest_mae * 100).toFixed(1)} p.p.). `
          : "No forecast: too few vacancies for this skill. "}
        The first and the latest years are incomplete, compare shares, not counts.
      </p>
      {data.neighbors.length > 0 && (
        <p className="text-sm">Similar skills: {data.neighbors.map((n) => n.skill).join(", ")}</p>
      )}
    </Card>
  );
}

function SkillsTable() {
  const [sort, setSort] = useState<SortKey>("demand");
  const [selected, setSelected] = useState<string | null>(null);
  const { data, error, loading } = useLoad(() => api.marketSkills(sort), [sort]);

  if (error) return <ErrorNote error={error} what="The skills table" />;
  if (loading || !data) return <Loading />;


  return (
    <div className="space-y-4">
      <div className="max-h-[28rem] overflow-auto rounded-2xl border border-line bg-white shadow-sm">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-milk text-xs uppercase tracking-wide text-muted">
            <tr>
              {COLUMNS.map((c) => (
                <th key={c.key} className="px-4 py-3 font-medium">
                  {c.sortable ? (
                    <button onClick={() => setSort(c.key as SortKey)} className={sort === c.key ? "font-medium text-sage-dark" : ""}>
                      {c.label} {sort === c.key ? "↓" : ""}
                    </button>
                  ) : c.label}
                </th>
              ))}
              <th className="px-4 py-3 font-medium">Demand share</th>
              <th className="px-4 py-3 font-medium">Supply share</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-line">
            {data.items.map((s) => (
              <tr key={s.skill} onClick={() => setSelected(s.skill)} className={`cursor-pointer hover:bg-milk ${selected === s.skill ? "bg-sage-tint" : ""}`}>
                <td className="px-4 py-2 font-medium">{s.skill}</td>
                <td className="px-4 py-2">{s.demand}</td>
                <td className="px-4 py-2">{s.supply}</td>
                <td className={`px-4 py-2 ${(s.growth ?? 0) >= 0 ? "text-sage-dark" : "text-clay-dark"}`}>{s.growth == null ? "—" : signed(s.growth)}</td>
                <td className="px-4 py-2">{s.gap_index == null ? "—" : s.gap_index.toFixed(2)}</td>
                <td className="px-4 py-2 text-muted">{(s.demand_share * 100).toFixed(1)}%</td>
                <td className="px-4 py-2 text-muted">{(s.supply_share * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-muted">
        Gap index above 1: fewer candidates than demand. Click a row for the history and the forecast.
      </p>
      {selected && <SkillDetail skill={selected} />}
    </div>
  );
}

export default function MarketPage() {
  const [showAll, setShowAll] = useState(false);
  return (
    <div className="space-y-10">
      <Header />
      <Hero />
      <Highlights />
      <section>
        <button className={buttonLightClass} onClick={() => setShowAll(!showAll)}>
          {showAll ? "Hide all skills" : "Show all skills"}
        </button>
        {showAll && <div className="mt-4"><SkillsTable /></div>}
      </section>
      <SourcesLine />
    </div>
  );
}
