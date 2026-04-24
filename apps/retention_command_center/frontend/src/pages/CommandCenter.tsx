import { useEffect, useState } from "react";
import Header from "../components/Header";
import MerchantDetail from "../components/MerchantDetail";
import MerchantList from "../components/MerchantList";
import SmallMultiples from "../components/SmallMultiples";
import StripPlot from "../components/StripPlot";
import SummaryCards from "../components/SummaryCards";
import { fetchOverview } from "../api";
import type { OverviewResponse } from "../types";

export default function CommandCenter() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [selected, setSelected] = useState<string | null>(null);

  useEffect(() => {
    fetchOverview().then(setOverview).catch(() => setOverview(null));
  }, []);

  const asOf = overview?.strip[0]?.merchant_id
    ? new Date().toISOString().slice(0, 10)
    : null;

  return (
    <>
      <Header asOf={asOf} />
      <main className="app-main">
        <div className="col">
          <SummaryCards totals={overview?.totals} />

          <div className="panel">
            <div className="panel-head">
              <h2>Attrition probability · one dot per active merchant</h2>
              <span className="aside">
                {overview ? `${overview.strip.length} merchants` : "—"}
              </span>
            </div>
            {overview ? (
              <StripPlot
                data={overview.strip}
                width={1500}
                height={170}
                onSelect={(id) => setSelected(id)}
              />
            ) : (
              <div className="loading">Loading…</div>
            )}
          </div>

          <div className="panel">
            <div className="panel-head">
              <h2>At-risk merchants · trailing 30 days · by segment</h2>
              <span className="aside">alerts trigger at −10% / −20% trailing 7-day volume</span>
            </div>
            {overview ? (
              <SmallMultiples series={overview.segment_series} />
            ) : (
              <div className="loading">Loading…</div>
            )}
          </div>

          <div className="grid main">
            <MerchantList selectedId={selected} onSelect={setSelected} />
            <MerchantDetail merchantId={selected} />
          </div>
        </div>
      </main>
    </>
  );
}
