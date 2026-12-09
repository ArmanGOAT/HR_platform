// Market radar: overview numbers, skills table with sorting, skill detail chart, roles chart.
// Every block loads on its own, so one missing endpoint does not break the others.
import { useState } from "react";

import { api } from "../api/client";
import { RolesChart, ShareLineChart } from "../components/charts";
import { Card, ErrorNote, Loading, PageTitle, Pill } from "../components/ui";
import { useLoad } from "../hooks/useLoad";

const pct = (x: number) => `${(x * 100).toFixed(0)}%`;
const signed = (x: number) => `${x > 0 ? "+" : ""}${(x * 100).toFixed(0)}%`;

function Overview() {
  const { data, error, loading } = useLoad(api.marketOverview, []);
  if (error) return <ErrorNote error={error} what="The market radar" />;
  if (loading || !data) return <Loading />;

  const list = (title: string, rows: { name: string; value: string }[]) => (
    <Card>
      <h3 className="mb-2 text-sm font-semibold">{title}</h3>
      <ul className="space-y-1 text-sm">
        {rows.slice(0, 5).map((r) => (
          <li key={r.name} className="flex justify-between"><span>{r.name}</span><span className="text-slate-500">{r.value}</span></li>
        ))}
      </ul>
    </Card>
  );

  return (
    <div className="space-y-4">
      <p className="text-sm text-slate-500">
        Quarter {data.quarter}, updated {data.updated_at.slice(0, 10)} · remote vacancies: {pct(data.remote_share)}
      </p>
      <div className="grid gap-4 sm:grid-cols-2 lg:grid-cols-4">
        {data.sources.map((s) => (
          <Card key={s.id}>
            <p className="text-xs uppercase text-slate-400">{s.side}</p>
            <p className="text-xl font-semibold">{s.items.toLocaleString()}</p>
            <p className="text-sm text-slate-500">{s.id} · {s.from}–{s.to}</p>
          </Card>
        ))}
      </div>
      <div className="grid gap-4 md:grid-cols-3">
        {list("Rising skills", data.rising.map((s) => ({ name: s.skill, value: signed(s.growth) })))}
        {list("Falling skills", data.falling.map((s) => ({ name: s.skill, value: signed(s.growth) })))}
        {list("Shortage (few candidates)", data.shortage.map((s) => ({ name: s.skill, value: `gap ${s.gap_index.toFixed(1)}` })))}
      </div>
      <Card>
        <h3 className="mb-2 text-sm font-semibold">Levels in vacancies</h3>
        <div className="flex flex-wrap gap-2">
          {Object.entries(data.levels).map(([level, share]) => <Pill key={level}>{level} {pct(share)}</Pill>)}
        </div>
      </Card>
    </div>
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
      <h3 className="font-semibold">{data.skill}: share of vacancies by year</h3>
      <ShareLineChart yearly={data.yearly} forecast={f} />
      <p className="text-xs text-slate-500">
        {f
          ? `Dashed: forecast for ${f.year} with an 80% interval (${f.model} ${f.version}, mean error on the last check ${(f.backtest_mae * 100).toFixed(1)} p.p.). Assumes the trend continues. `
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
      <div className="max-h-[28rem] overflow-auto rounded-xl border border-slate-200 bg-white shadow-sm dark:border-slate-800 dark:bg-slate-900">
        <table className="w-full text-left text-sm">
          <thead className="sticky top-0 bg-white text-xs uppercase text-slate-500 dark:bg-slate-900">
            <tr>
              {COLUMNS.map((c) => (
                <th key={c.key} className="px-4 py-2">
                  {c.sortable ? (
                    <button onClick={() => setSort(c.key as SortKey)} className={sort === c.key ? "font-bold text-slate-900 dark:text-white" : ""}>
                      {c.label} {sort === c.key ? "↓" : ""}
                    </button>
                  ) : c.label}
                </th>
              ))}
              <th className="px-4 py-2">Demand share</th>
              <th className="px-4 py-2">Supply share</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-200 dark:divide-slate-800">
            {data.items.map((s) => (
              <tr key={s.skill} onClick={() => setSelected(s.skill)} className={`cursor-pointer hover:bg-slate-50 dark:hover:bg-slate-800/50 ${selected === s.skill ? "bg-indigo-50 dark:bg-indigo-500/10" : ""}`}>
                <td className="px-4 py-2 font-medium">{s.skill}</td>
                <td className="px-4 py-2">{s.demand}</td>
                <td className="px-4 py-2">{s.supply}</td>
                <td className={`px-4 py-2 ${(s.growth ?? 0) >= 0 ? "text-emerald-600" : "text-red-600"}`}>{s.growth == null ? "—" : signed(s.growth)}</td>
                <td className="px-4 py-2">{s.gap_index == null ? "—" : s.gap_index.toFixed(2)}</td>
                <td className="px-4 py-2 text-slate-500">{(s.demand_share * 100).toFixed(1)}%</td>
                <td className="px-4 py-2 text-slate-500">{(s.supply_share * 100).toFixed(1)}%</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
      <p className="text-xs text-slate-500">
        Gap index above 1: fewer candidates than demand. Click a row for the history and the forecast.
      </p>
      {selected && <SkillDetail skill={selected} />}
    </div>
  );
}

function Roles() {
  const { data, error, loading } = useLoad(api.marketRoles, []);
  if (error) return <ErrorNote error={error} what="The roles chart" />;
  if (loading || !data) return <Loading />;
  return (
    <Card>
      <RolesChart roles={data.items} />
      <p className="mt-2 text-xs text-slate-500">Bar: share of vacancies in the latest year. Blue: forecast with the 80% interval.</p>
    </Card>
  );
}

export default function MarketPage() {
  return (
    <div className="space-y-10">
      <PageTitle title="Market radar" subtitle="Demand and supply of skills in the Uzbek IT market." />
      <section><Overview /></section>
      <section>
        <h2 className="mb-3 text-lg font-semibold">Skills</h2>
        <SkillsTable />
      </section>
      <section>
        <h2 className="mb-3 text-lg font-semibold">Roles</h2>
        <Roles />
      </section>
    </div>
  );
}
