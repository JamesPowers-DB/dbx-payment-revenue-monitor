import { extent, max } from "d3-array";
import { scaleLinear, scaleTime } from "d3-scale";
import { area as d3Area, line as d3Line, curveMonotoneX } from "d3-shape";
import { useMemo } from "react";

import type { ForecastPoint, HistoryPoint } from "../types";
import { fmtUSD } from "../lib/format";

interface Props {
  history: HistoryPoint[];
  forecast: ForecastPoint[];
  scenarioPct: number;
}

/**
 * Small multiples — one mini forecast chart per industry_segment.
 * Shared y-axis so magnitude comparisons are honest. Shows history line
 * + forecast dashed + 90% band in the same language as the main chart.
 */
export default function SegmentMultiples({ history, forecast, scenarioPct }: Props) {
  const bySegment = useMemo(() => {
    const segments = Array.from(new Set(history.map((h) => h.industry_segment))).sort();
    const map = new Map<
      string,
      { hist: { date: Date; value: number }[]; fc: { date: Date; value: number; lower: number; upper: number }[] }
    >();
    const factor = 1 + scenarioPct / 100;
    for (const seg of segments) {
      const hist = history
        .filter((h) => h.industry_segment === seg)
        .map((h) => ({ date: new Date(h.revenue_month), value: h.gross_volume }))
        .sort((a, b) => a.date.getTime() - b.date.getTime());
      const fc = forecast
        .filter((f) => f.industry_segment === seg)
        .map((f) => ({
          date: new Date(f.revenue_month),
          value: f.forecast_gross_volume * factor,
          lower: (f.forecast_lower_bound ?? f.forecast_gross_volume) * factor,
          upper: (f.forecast_upper_bound ?? f.forecast_gross_volume) * factor,
        }))
        .sort((a, b) => a.date.getTime() - b.date.getTime());
      map.set(seg, { hist, fc });
    }
    return map;
  }, [history, forecast, scenarioPct]);

  // Shared scales for visual comparability
  const allDates: Date[] = [];
  let yMaxVal = 0;
  for (const { hist, fc } of bySegment.values()) {
    for (const p of hist) {
      allDates.push(p.date);
      if (p.value > yMaxVal) yMaxVal = p.value;
    }
    for (const p of fc) {
      allDates.push(p.date);
      if (p.upper > yMaxVal) yMaxVal = p.upper;
    }
  }
  const [dMin, dMax] = extent(allDates) as [Date, Date];

  const w = 320;
  const h = 110;
  const pad = { top: 10, right: 8, bottom: 20, left: 36 };
  const x = scaleTime().domain([dMin, dMax]).range([pad.left, w - pad.right]);
  const y = scaleLinear()
    .domain([0, yMaxVal || 1])
    .range([h - pad.bottom, pad.top])
    .nice();

  const line = d3Line<{ date: Date; value: number }>()
    .x((d) => x(d.date))
    .y((d) => y(d.value))
    .curve(curveMonotoneX);
  const band = d3Area<{ date: Date; lower: number; upper: number }>()
    .x((d) => x(d.date))
    .y0((d) => y(d.lower))
    .y1((d) => y(d.upper))
    .curve(curveMonotoneX);

  return (
    <div className="grid cols-2" style={{ gap: "var(--s-4)" }}>
      {Array.from(bySegment.entries()).map(([seg, series]) => {
        const latest = series.hist.length ? series.hist[series.hist.length - 1] : null;
        const projected = series.fc.length ? series.fc[series.fc.length - 1] : null;
        const histPath = line(series.hist) || "";
        const bandPath = band(series.fc) || "";
        const fcPath = line(
          series.fc.map((d) => ({ date: d.date, value: d.value }))
        ) || "";
        const connector =
          latest && series.fc.length > 0
            ? `M${x(latest.date)},${y(latest.value)} L${x(series.fc[0].date)},${y(series.fc[0].value)}`
            : "";
        return (
          <div key={seg} className="mini-panel">
            <div className="title">
              <span>{seg}</span>
              <span className="mono">
                {projected ? fmtUSD(projected.value, true) : "—"} in 3mo
              </span>
            </div>
            <div className="chart-wrap">
              <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`${seg} forecast`}>
                {y.ticks(3).map((t, i) => (
                  <g key={i} transform={`translate(0,${y(t)})`}>
                    <line className="fc-reference-line" x1={pad.left} x2={w - pad.right} y1={0} y2={0} />
                    <text className="fc-axis-value" x={pad.left - 6} y={3} textAnchor="end">
                      {fmtUSD(t, true)}
                    </text>
                  </g>
                ))}
                <path className="fc-band" d={bandPath} />
                <path className="fc-history-line" d={histPath} />
                {connector && <path className="fc-forecast-line" d={connector} />}
                <path className="fc-forecast-line" d={fcPath} />
                <line className="axis-line" x1={pad.left} y1={y(0)} x2={w - pad.right} y2={y(0)} />
              </svg>
            </div>
          </div>
        );
      })}
    </div>
  );
}
