import type { OverviewTotals } from "../types";
import { fmtInt, fmtUSD } from "../lib/format";

interface Props {
  totals?: OverviewTotals;
}

export default function SummaryCards({ totals }: Props) {
  const t = totals ?? {
    total_merchants: 0,
    at_risk_merchants: 0,
    at_risk_exposure: 0,
    critical_merchants: 0,
  };
  const atRiskPct =
    t.total_merchants > 0 ? (100 * t.at_risk_merchants) / t.total_merchants : 0;

  return (
    <div className="grid cols-4">
      <div className="panel">
        <div className="stat">
          <div className="label">Active merchants scored</div>
          <div className="value">{fmtInt(t.total_merchants)}</div>
          <div className="delta">model: attrition_risk@Champion</div>
        </div>
      </div>
      <div className="panel">
        <div className="stat">
          <div className="label">At-risk (Critical + High)</div>
          <div className="value">{fmtInt(t.at_risk_merchants)}</div>
          <div className="delta">
            {atRiskPct.toFixed(1)}% of active merchants
          </div>
        </div>
      </div>
      <div className="panel">
        <div className="stat">
          <div className="label">Critical tier</div>
          <div className="value">{fmtInt(t.critical_merchants)}</div>
          <div className="delta">P(close) ≥ 0.75</div>
        </div>
      </div>
      <div className="panel">
        <div className="stat">
          <div className="label">At-risk liquidated damages exposure</div>
          <div className="value">{fmtUSD(t.at_risk_exposure, true)}</div>
          <div className="delta">total termination-fee recovery opportunity</div>
        </div>
      </div>
    </div>
  );
}
