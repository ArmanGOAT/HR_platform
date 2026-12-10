// KPI tile: small caption, big number, optional hint. Used on the overview and the market radar.
import type { ReactNode } from "react";

import { Card } from "./ui";

export default function StatCard({ label, value, hint, icon }: { label: string; value: string; hint?: string; icon?: ReactNode }) {
  return (
    <Card>
      <div className="flex items-center justify-between text-muted/70">
        <p className="text-xs font-medium uppercase tracking-wide text-muted">{label}</p>
        {icon}
      </div>
      <p className="mt-2 text-3xl font-medium tabular-nums tracking-tight text-ink">{value}</p>
      {hint && <p className="mt-1 text-xs text-muted">{hint}</p>}
    </Card>
  );
}
