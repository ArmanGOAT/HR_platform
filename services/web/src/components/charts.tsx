// Two small charts in plain SVG (no chart library). Shares are fractions: 0.11 = 11 %.
import type { Forecast, MarketRole, YearShare } from "../api/types";

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

/** Line of the yearly share + dashed segment to the forecast point with its 80 % interval band. */
export function ShareLineChart({ yearly, forecast }: { yearly: YearShare[]; forecast: Forecast | null }) {
  const W = 640, H = 280, L = 48, R = 20, T = 16, B = 32;
  if (yearly.length === 0) return <p className="text-sm text-slate-500">No yearly data.</p>;

  const years = [...yearly.map((p) => p.year), ...(forecast ? [forecast.year] : [])];
  const minYear = Math.min(...years), maxYear = Math.max(...years);
  const maxY = Math.max(...yearly.map((p) => p.share), forecast?.high ?? 0) * 1.15 || 1;

  // data -> pixels
  const x = (year: number) => L + (maxYear === minYear ? 0.5 : (year - minYear) / (maxYear - minYear)) * (W - L - R);
  const y = (share: number) => T + (1 - share / maxY) * (H - T - B);

  const last = yearly[yearly.length - 1];
  const line = yearly.map((p) => `${x(p.year)},${y(p.share)}`).join(" ");
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * maxY);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Share of vacancies by year with forecast">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="stroke-slate-200 dark:stroke-slate-800" />
          <text x={L - 6} y={y(t) + 4} textAnchor="end" className="fill-slate-500 text-[11px]">{pct(t)}</text>
        </g>
      ))}
      {Array.from(new Set(years)).map((year) => (
        <text key={year} x={x(year)} y={H - 10} textAnchor="middle" className="fill-slate-500 text-[11px]">{year}</text>
      ))}

      {forecast && (
        <>
          {/* interval band: from the last known point to the [low, high] range of the forecast year */}
          <polygon
            points={`${x(last.year)},${y(last.share)} ${x(forecast.year)},${y(forecast.high)} ${x(forecast.year)},${y(forecast.low)}`}
            className="fill-indigo-500/20"
          />
          <line x1={x(last.year)} y1={y(last.share)} x2={x(forecast.year)} y2={y(forecast.share)} strokeDasharray="5 4" className="stroke-indigo-500" strokeWidth={2} />
          <circle cx={x(forecast.year)} cy={y(forecast.share)} r={5} className="fill-white stroke-indigo-500 dark:fill-slate-900" strokeWidth={2} />
          <text x={x(forecast.year)} y={y(forecast.high) - 6} textAnchor="end" className="fill-indigo-600 text-[11px] dark:fill-indigo-300">
            {pct(forecast.share)} ({pct(forecast.low)}–{pct(forecast.high)})
          </text>
        </>
      )}

      <polyline points={line} fill="none" className="stroke-slate-700 dark:stroke-slate-200" strokeWidth={2} />
      {yearly.map((p) => (
        <circle key={p.year} cx={x(p.year)} cy={y(p.share)} r={3.5} className="fill-slate-700 dark:fill-slate-200">
          <title>{`${p.year}: ${pct(p.share)} (${p.demand} vacancies)`}</title>
        </circle>
      ))}
    </svg>
  );
}

/** One row per role: bar = share in the latest year, line = forecast 80 % interval, dot = forecast. */
export function RolesChart({ roles }: { roles: MarketRole[] }) {
  const rowH = 30, L = 90, R = 60, W = 640;
  const H = roles.length * rowH + 8;
  const maxX = Math.max(...roles.map((r) => Math.max(r.share, r.forecast?.high ?? 0)), 0.01) * 1.05;
  const x = (share: number) => L + (share / maxX) * (W - L - R);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Share of vacancies by role">
      {roles.map((r, i) => {
        const cy = i * rowH + rowH / 2 + 4;
        return (
          <g key={r.role}>
            <text x={L - 8} y={cy + 4} textAnchor="end" className="fill-slate-700 text-[12px] dark:fill-slate-300">{r.role}</text>
            <rect x={L} y={cy - 8} width={x(r.share) - L} height={16} rx={3} className="fill-slate-400 dark:fill-slate-600">
              <title>{`${r.role}: ${pct(r.share)} of vacancies, ${r.demand} vacancies`}</title>
            </rect>
            {r.forecast && (
              <>
                <line x1={x(r.forecast.low)} x2={x(r.forecast.high)} y1={cy} y2={cy} className="stroke-indigo-500" strokeWidth={2} />
                <circle cx={x(r.forecast.share)} cy={cy} r={4} className="fill-indigo-500">
                  <title>{`${r.forecast.year}: ${pct(r.forecast.share)} (${pct(r.forecast.low)}–${pct(r.forecast.high)})`}</title>
                </circle>
              </>
            )}
            <text x={W - R + 6} y={cy + 4} className="fill-slate-500 text-[11px]">{pct(r.share)}</text>
          </g>
        );
      })}
    </svg>
  );
}
