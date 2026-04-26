import { useEffect, useMemo, useState } from "react";

import ControlBar from "../components/ControlBar";
import ForecastChart from "../components/ForecastChart";
import Header from "../components/Header";
import MoversTable from "../components/MoversTable";
import SegmentMultiples from "../components/SegmentMultiples";
import SummaryCards from "../components/SummaryCards";
import { fetchMovers, fetchOverview } from "../api";
import type { MoversResponse, OverviewResponse } from "../types";

export default function ForecastExplorer() {
  const [overview, setOverview] = useState<OverviewResponse | null>(null);
  const [overviewError, setOverviewError] = useState<string | null>(null);
  const [movers, setMovers] = useState<MoversResponse | null>(null);
  const [segment, setSegment] = useState<string>("all");
  const [showMacro, setShowMacro] = useState<boolean>(false);
  const [scenarioPct, setScenarioPct] = useState<number>(0);

  useEffect(() => {
    fetchOverview()
      .then((r) => { setOverview(r); setOverviewError(null); })
      .catch((e) => { setOverview(null); setOverviewError(String(e)); });
    fetchMovers(10).then(setMovers).catch(() => setMovers(null));
  }, []);

  const segments = useMemo(() => {
    if (!overview) return [];
    // History uses actual segment names (discretionary / non-discretionary).
    // Forecast additionally carries the "all" aggregate — we don't expose it here.
    const seen = new Set(overview.history.map((h) => h.industry_segment));
    return Array.from(seen).sort();
  }, [overview]);

  const asOf = useMemo(() => {
    if (!overview?.forecast?.length) return null;
    return new Date().toISOString().slice(0, 10);
  }, [overview]);

  return (
    <>
      <Header asOf={asOf} />
      <main className="app-main">
        <div className="col">
          <SummaryCards summary={overview?.summary} />

          <ControlBar
            segment={segment}
            onSegmentChange={setSegment}
            showMacro={showMacro}
            onMacroToggle={setShowMacro}
            scenarioPct={scenarioPct}
            onScenarioChange={setScenarioPct}
            segments={segments}
          />

          <div className="panel">
            <div className="panel-head">
              <h2>Portfolio volume · 24-month history + 3-month forecast</h2>
              <span className="aside">segment: {segment}</span>
            </div>
            {overview ? (
              <ForecastChart
                history={overview.history}
                forecast={overview.forecast}
                macro={overview.macro}
                segment={segment}
                showMacro={showMacro}
                scenarioPct={scenarioPct}
                width={1500}
                height={380}
              />
            ) : overviewError ? (
              <div className="loading">Failed to load forecast: {overviewError}</div>
            ) : (
              <div className="loading">Loading forecast…</div>
            )}
          </div>

          <div className="panel">
            <div className="panel-head">
              <h2>Segment small multiples · shared y-axis</h2>
              <span className="aside">scenario applied: {scenarioPct > 0 ? "+" : ""}{scenarioPct.toFixed(1)}%</span>
            </div>
            {overview ? (
              <SegmentMultiples
                history={overview.history}
                forecast={overview.forecast}
                scenarioPct={scenarioPct}
              />
            ) : overviewError ? (
              <div className="loading">Failed to load: {overviewError}</div>
            ) : (
              <div className="loading">Loading…</div>
            )}
          </div>

          <MoversTable data={movers} />
        </div>
      </main>
    </>
  );
}
