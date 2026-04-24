import { fmtPct, fmtUSD } from "../lib/format";
import type { SummaryFields } from "../types";

interface Props {
  summary?: SummaryFields;
}

export default function SummaryCards({ summary }: Props) {
  const s = summary ?? ({} as SummaryFields);

  const projectedDeltaVsPriorMonth =
    s.projected_month_end && s.prior_month_volume
      ? (s.projected_month_end / s.prior_month_volume - 1) * 100
      : null;

  const yoyPct =
    s.prior_year_volume && s.projected_month_end
      ? (s.projected_month_end / s.prior_year_volume - 1) * 100
      : null;

  return (
    <div className="grid cols-4">
      <div className="panel">
        <div className="stat">
          <div className="label">Month-to-date volume</div>
          <div className="value">{fmtUSD(s.mtd_volume, true)}</div>
          <div className="delta">actual · refreshed nightly</div>
        </div>
      </div>

      <div className="panel">
        <div className="stat">
          <div className="label">Projected month-end</div>
          <div className="value">{fmtUSD(s.projected_month_end, true)}</div>
          <div className="delta">
            band {fmtUSD(s.projected_month_end_lower, true)} — {fmtUSD(s.projected_month_end_upper, true)}
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="stat">
          <div className="label">Prior month actual</div>
          <div className="value">{fmtUSD(s.prior_month_volume, true)}</div>
          <div className="delta">
            projected MoM{" "}
            <span className="mono">{fmtPct(projectedDeltaVsPriorMonth)}</span>
          </div>
        </div>
      </div>

      <div className="panel">
        <div className="stat">
          <div className="label">YoY — same month last year</div>
          <div className="value">{fmtUSD(s.prior_year_volume, true)}</div>
          <div className="delta">
            projected YoY <span className="mono">{fmtPct(yoyPct)}</span>
          </div>
        </div>
      </div>
    </div>
  );
}
