import { extent, max } from "d3-array";
import { scaleLinear, scaleTime } from "d3-scale";
import { line as d3Line, curveMonotoneX } from "d3-shape";
import { useMemo } from "react";
import type { SegmentSeriesPoint } from "../types";

interface Props {
  series: SegmentSeriesPoint[];
}

/**
 * Small multiples — one mini chart per industry_segment showing the
 * trailing-30-day at-risk merchant count. All panels share the y-scale
 * so magnitude comparisons are honest at a glance.
 */
export default function SmallMultiples({ series }: Props) {
  const bySegment = useMemo(() => {
    const map = new Map<string, { date: Date; y: number }[]>();
    for (const row of series) {
      const arr = map.get(row.industry_segment) ?? [];
      arr.push({ date: new Date(row.activity_date), y: row.at_risk_count });
      map.set(row.industry_segment, arr);
    }
    for (const arr of map.values()) arr.sort((a, b) => a.date.getTime() - b.date.getTime());
    return map;
  }, [series]);

  const order = ["discretionary", "non-discretionary"];
  const sorted = Array.from(bySegment.entries()).sort(
    (a, b) => order.indexOf(a[0]) - order.indexOf(b[0])
  );

  const [globalMin, globalMax] = useMemo(() => {
    const all = series.map((s) => new Date(s.activity_date));
    const e = extent(all) as [Date, Date];
    return e;
  }, [series]);

  const yMax = useMemo(() => max(series, (d) => d.at_risk_count) ?? 1, [series]);

  const w = 220;
  const h = 56;
  const pad = { top: 8, right: 10, bottom: 14, left: 24 };

  const x = scaleTime().domain([globalMin, globalMax]).range([pad.left, w - pad.right]);
  const y = scaleLinear().domain([0, yMax]).range([h - pad.bottom, pad.top]).nice();

  const line = d3Line<{ date: Date; y: number }>()
    .x((d) => x(d.date))
    .y((d) => y(d.y))
    .curve(curveMonotoneX);

  return (
    <div className="grid cols-2" style={{ gap: "var(--s-4)" }}>
      {sorted.map(([segment, points]) => {
        const latest = points.length ? points[points.length - 1].y : 0;
        const path = line(points) || "";
        return (
          <div key={segment} className="mini-panel">
            <div className="title">
              <span>{segment}</span>
              <span className="mono">{latest} at-risk</span>
            </div>
            <div className="chart-wrap">
              <svg viewBox={`0 0 ${w} ${h}`} role="img" aria-label={`${segment} at-risk trend`}>
                {/* y-axis max + zero tick */}
                <text className="axis-tick" x={pad.left - 4} y={y(yMax) + 3} textAnchor="end">
                  {yMax}
                </text>
                <text className="axis-tick" x={pad.left - 4} y={y(0) + 3} textAnchor="end">
                  0
                </text>
                <line className="axis-line" x1={pad.left} y1={y(0)} x2={w - pad.right} y2={y(0)} />
                <path className="spark-path" d={path} />
              </svg>
            </div>
          </div>
        );
      })}
    </div>
  );
}
