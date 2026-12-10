// Two small charts in plain SVG (no chart library). Shares are fractions: 0.11 = 11 %.
import type { Forecast, MarketRole, YearShare } from "../api/types";

const pct = (x: number) => `${(x * 100).toFixed(1)}%`;

/** Line of the yearly share + dashed segment to the forecast point with its 80 % interval band. */
export function ShareLineChart({ yearly, forecast }: { yearly: YearShare[]; forecast: Forecast | null }) {
  const W = 640, H = 280, L = 48, R = 20, T = 16, B = 32;
  if (yearly.length === 0) return <p className="text-sm text-muted">No yearly data.</p>;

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
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="stroke-line" />
          <text x={L - 6} y={y(t) + 4} textAnchor="end" className="fill-muted text-[11px]">{pct(t)}</text>
        </g>
      ))}
      {Array.from(new Set(years)).map((year) => (
        <text key={year} x={x(year)} y={H - 10} textAnchor="middle" className="fill-muted text-[11px]">{year}</text>
      ))}

      {forecast && (
        <>
          {/* interval band: from the last known point to the [low, high] range of the forecast year */}
          <polygon
            points={`${x(last.year)},${y(last.share)} ${x(forecast.year)},${y(forecast.high)} ${x(forecast.year)},${y(forecast.low)}`}
            className="fill-sage/20"
          />
          <line x1={x(last.year)} y1={y(last.share)} x2={x(forecast.year)} y2={y(forecast.share)} strokeDasharray="5 4" className="stroke-sage" strokeWidth={2} />
          <circle cx={x(forecast.year)} cy={y(forecast.share)} r={5} className="fill-white stroke-sage" strokeWidth={2} />
          <text x={x(forecast.year)} y={y(forecast.high) - 6} textAnchor="end" className="fill-sage-dark text-[11px]">
            {pct(forecast.share)} ({pct(forecast.low)}–{pct(forecast.high)})
          </text>
        </>
      )}

      <polyline points={line} pathLength={1} className="draw-in stroke-ink" fill="none" strokeWidth={2} />
      {yearly.map((p) => (
        <circle key={p.year} cx={x(p.year)} cy={y(p.share)} r={3.5} className="fill-ink">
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
            <text x={L - 8} y={cy + 4} textAnchor="end" className="fill-ink text-[12px]">{r.role}</text>
            <rect x={L} y={cy - 8} width={x(r.share) - L} height={16} rx={3} className="fill-muted">
              <title>{`${r.role}: ${pct(r.share)} of vacancies, ${r.demand} vacancies`}</title>
            </rect>
            {r.forecast && (
              <>
                <line x1={x(r.forecast.low)} x2={x(r.forecast.high)} y1={cy} y2={cy} className="stroke-sage" strokeWidth={2} />
                <circle cx={x(r.forecast.share)} cy={cy} r={4} className="fill-sage">
                  <title>{`${r.forecast.year}: ${pct(r.forecast.share)} (${pct(r.forecast.low)}–${pct(r.forecast.high)})`}</title>
                </circle>
              </>
            )}
            <text x={W - R + 6} y={cy + 4} className="fill-muted text-[11px]">{pct(r.share)}</text>
          </g>
        );
      })}
    </svg>
  );
}

// Colors for roles (colour-blind friendly categorical palette).
export const ROLE_COLORS = ["#6b9080", "#8fa9c4", "#d4b48c", "#c98b7a", "#a79fc4", "#9aa36b", "#a4c3b2", "#7a847f"];

/** Hero chart: yearly share of each role + dashed forecast segment with an 80 % band. `active` role is highlighted. */
export function RolesTrendChart({ roles, active, onActive }: { roles: MarketRole[]; active: string | null; onActive: (role: string | null) => void }) {
  const W = 760, H = 360, L = 48, R = 24, T = 16, B = 32;
  const rows = roles.map((r) => ({ ...r, yearly: r.yearly.filter((p) => p.year >= 2019) }));
  const years = rows.flatMap((r) => [...r.yearly.map((p) => p.year), ...(r.forecast ? [r.forecast.year] : [])]);
  const minYear = Math.min(...years), maxYear = Math.max(...years);
  const maxY = Math.max(...rows.flatMap((r) => [...r.yearly.map((p) => p.share), r.forecast?.high ?? 0])) * 1.1 || 1;
  const x = (year: number) => L + ((year - minYear) / (maxYear - minYear || 1)) * (W - L - R);
  const y = (share: number) => T + (1 - share / maxY) * (H - T - B);
  const ticks = [0, 0.25, 0.5, 0.75, 1].map((f) => f * maxY);

  return (
    <svg viewBox={`0 0 ${W} ${H}`} className="w-full" role="img" aria-label="Share of vacancies by role and year, with the 2027 forecast">
      {ticks.map((t) => (
        <g key={t}>
          <line x1={L} x2={W - R} y1={y(t)} y2={y(t)} className="stroke-line" />
          <text x={L - 6} y={y(t) + 4} textAnchor="end" className="fill-muted text-[11px]">{(t * 100).toFixed(0)}%</text>
        </g>
      ))}
      {Array.from({ length: maxYear - minYear + 1 }, (_, i) => minYear + i).map((year) => (
        <text key={year} x={x(year)} y={H - 10} textAnchor="middle" className="fill-muted text-[11px]">{year}</text>
      ))}
      {rows.map((r, i) => {
        const color = ROLE_COLORS[i % ROLE_COLORS.length];
        const last = r.yearly[r.yearly.length - 1];
        const opacity = active && active !== r.role ? 0.15 : 1;
        const f = r.forecast;
        return (
          <g key={r.role} opacity={opacity} onMouseEnter={() => onActive(r.role)} onMouseLeave={() => onActive(null)}>
            {f && last && (
              <>
                <polygon points={`${x(last.year)},${y(last.share)} ${x(f.year)},${y(f.high)} ${x(f.year)},${y(f.low)}`} fill={color} fillOpacity={0.2} />
                <line x1={x(last.year)} y1={y(last.share)} x2={x(f.year)} y2={y(f.share)} stroke={color} strokeWidth={2.5} strokeDasharray="5 4" />
                <circle cx={x(f.year)} cy={y(f.share)} r={5} fill="white" stroke={color} strokeWidth={2.5}>
                  <title>{`${r.role} ${f.year}: ${pct(f.share)} (${pct(f.low)}–${pct(f.high)})`}</title>
                </circle>
              </>
            )}
            <polyline points={r.yearly.map((p) => `${x(p.year)},${y(p.share)}`).join(" ")} pathLength={1} className="draw-in" fill="none" stroke={color} strokeWidth={active === r.role ? 3.5 : 2.5} />
            {r.yearly.map((p) => (
              <circle key={p.year} cx={x(p.year)} cy={y(p.share)} r={3} fill={color}>
                <title>{`${r.role} ${p.year}: ${pct(p.share)} (${p.demand} vacancies)`}</title>
              </circle>
            ))}
          </g>
        );
      })}
    </svg>
  );
}

/** Horizontal bars. `signed` = diverging around zero (green right, red left), otherwise plain bars to the right. */
export function HBars({ rows, signed = false, color = "bg-sage" }: { rows: { label: string; value: number; text: string }[]; signed?: boolean; color?: string }) {
  const max = Math.max(...rows.map((r) => Math.abs(r.value)), 0.0001);
  return (
    <ul className="space-y-2">
      {rows.map((r) => {
        const w = `${(Math.abs(r.value) / max) * (signed ? 50 : 100)}%`;
        const tone = signed ? (r.value >= 0 ? "bg-sage" : "bg-clay") : color;
        return (
          <li key={r.label} className="grid grid-cols-[7rem_1fr_3.5rem] items-center gap-2 text-sm">
            <span className="truncate">{r.label}</span>
            <div className="relative h-4 rounded bg-sand/40">
              {signed && <div className="absolute inset-y-0 left-1/2 w-px bg-muted/60" />}
              <div
                className={`absolute inset-y-0 rounded grow-x ${tone}`}
                style={signed ? { width: w, [r.value >= 0 ? "left" : "right"]: "50%" } : { width: w, left: 0 }}
              />
            </div>
            <span className="text-right tabular-nums text-ink/80">{r.text}</span>
          </li>
        );
      })}
    </ul>
  );
}
