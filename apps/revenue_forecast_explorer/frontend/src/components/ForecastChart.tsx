import { extent, max } from "d3-array";
import { scaleLinear, scaleTime } from "d3-scale";
import { area as d3Area, line as d3Line, curveMonotoneX } from "d3-shape";
import { useMemo, useState } from "react";

import type { ForecastPoint, HistoryPoint, MacroPoint } from "../types";
import { fmtUSD } from "../lib/format";

interface Props {
  history: HistoryPoint[];
  forecast: ForecastPoint[];
  macro: MacroPoint[];
  segment: string;               // "all" | "discretionary" | "non-discretionary"
  showMacro: boolean;
  scenarioPct: number;           // e.g. -2 ... +5 — applied to forecast values
  width?: number;
  height?: number;
}

/**
 * Forecast chart — history line + forecast dashed + confidence band +
 * optional macro overlay on a secondary axis + shaded divergence window.
 *
 * d3-scale / d3-shape produce the paths; React renders every SVG node.
 */
export default function ForecastChart({
  history,
  forecast,
  macro,
  segment,
  showMacro,
  scenarioPct,
  width = 1400,
  height = 360,
}: Props) {
  const pad = { top: 24, right: showMacro ? 64 : 24, bottom: 30, left: 72 };

  const data = useMemo(() => {
    // Aggregate to the selected segment.
    const aggregate = segment === "all";
    const histFiltered = aggregate
      ? aggregateByMonth(history)
      : history.filter((h) => h.industry_segment === segment)
          .map((h) => ({ date: new Date(h.revenue_month), value: h.gross_volume }));

    const fcFiltered = (aggregate
      ? forecast.filter((f) => f.industry_segment === "all")
      : forecast.filter((f) => f.industry_segment === segment)
    ).map((f) => {
      const factor = 1 + scenarioPct / 100;
      return {
        date: new Date(f.revenue_month),
        value: f.forecast_gross_volume * factor,
        lower: (f.forecast_lower_bound ?? f.forecast_gross_volume) * factor,
        upper: (f.forecast_upper_bound ?? f.forecast_gross_volume) * factor,
      };
    });

    const macroFiltered = aggregate
      ? aggregateMacroBySegment(macro, "discretionary")   // default overlay tracks discretionary
      : macro
          .filter((m) => m.industry_segment === segment)
          .reduce(collapseMacroByMonth, [] as { date: Date; value: number }[]);

    return { hist: histFiltered, fc: fcFiltered, macroLine: macroFiltered };
  }, [history, forecast, macro, segment, scenarioPct]);

  const [hover, setHover] = useState<{ x: number; y: number; label: string; value: string } | null>(null);

  const scales = useMemo(() => {
    const innerW = width - pad.left - pad.right;
    const innerH = height - pad.top - pad.bottom;

    const allDates = [
      ...data.hist.map((d) => d.date),
      ...data.fc.map((d) => d.date),
    ];
    const [dMin, dMax] = extent(allDates) as [Date, Date];
    const yMaxVal = max([
      ...data.hist.map((d) => d.value),
      ...data.fc.map((d) => d.upper ?? d.value),
    ]) ?? 1;

    const x = scaleTime().domain([dMin, dMax]).range([0, innerW]);
    const y = scaleLinear().domain([0, yMaxVal]).range([innerH, 0]).nice();

    const macroMax = max(data.macroLine, (d) => d.value) ?? 120;
    const macroMin = Math.max(0, Math.min(...(data.macroLine.map((d) => d.value).length ? data.macroLine.map((d) => d.value) : [80])) - 5);
    const yMacro = scaleLinear().domain([macroMin, macroMax]).range([innerH, 0]).nice();

    return { x, y, yMacro, innerW, innerH };
  }, [data, width, height, pad.bottom, pad.left, pad.right, pad.top]);

  const { x, y, yMacro, innerW, innerH } = scales;

  const lineGen = d3Line<{ date: Date; value: number }>()
    .x((d) => x(d.date))
    .y((d) => y(d.value))
    .curve(curveMonotoneX);

  const bandGen = d3Area<{ date: Date; lower: number; upper: number }>()
    .x((d) => x(d.date))
    .y0((d) => y(d.lower))
    .y1((d) => y(d.upper))
    .curve(curveMonotoneX);

  const macroLineGen = d3Line<{ date: Date; value: number }>()
    .x((d) => x(d.date))
    .y((d) => yMacro(d.value))
    .curve(curveMonotoneX);

  const histPath = lineGen(data.hist) || "";
  const fcLinePath = lineGen(
    data.fc.map((d) => ({ date: d.date, value: d.value }))
  ) || "";
  const bandPath = bandGen(data.fc) || "";
  const macroPath = macroLineGen(data.macroLine) || "";

  // y ticks at 5 nice values
  const yTicks = y.ticks(5);

  // x ticks: first of each quarter for readability
  const xTicks = useMemo(() => {
    const [dMin, dMax] = x.domain() as [Date, Date];
    const ticks: Date[] = [];
    const d = new Date(Date.UTC(dMin.getUTCFullYear(), Math.floor(dMin.getUTCMonth() / 3) * 3, 1));
    while (d <= dMax) {
      ticks.push(new Date(d));
      d.setUTCMonth(d.getUTCMonth() + 3);
    }
    return ticks;
  }, [x]);

  // Divergence window: 2025-02-01 to 2025-06-30 — echoes the shaded macro period
  const divStart = new Date("2025-02-01");
  const divEnd = new Date("2025-06-30");

  const referenceValue = data.hist.length ? data.hist[data.hist.length - 1].value : 0;

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Revenue forecast chart">
        {/* Divergence window shading — sits under everything */}
        <g transform={`translate(${pad.left},${pad.top})`}>
          <rect
            className="fc-divergence"
            x={Math.max(0, x(divStart))}
            y={0}
            width={Math.max(0, x(divEnd) - x(divStart))}
            height={innerH}
          />
          <text
            className="fc-divergence-label"
            x={Math.max(4, x(divStart)) + 6}
            y={14}
          >
            macro divergence window (feb–jun 2025)
          </text>

          {/* y grid + tick labels (volume axis) */}
          {yTicks.map((t, i) => (
            <g key={i} transform={`translate(0,${y(t)})`}>
              <line
                className="fc-reference-line"
                x1={0}
                x2={innerW}
                y1={0}
                y2={0}
              />
              <text className="fc-axis-value" x={-8} y={3} textAnchor="end">
                {fmtUSD(t, true)}
              </text>
            </g>
          ))}

          {/* macro y-axis (secondary) */}
          {showMacro && (
            <g>
              {yMacro.ticks(4).map((t, i) => (
                <text
                  key={i}
                  className="fc-axis-value"
                  x={innerW + 8}
                  y={yMacro(t) + 3}
                  textAnchor="start"
                >
                  {t.toFixed(0)}
                </text>
              ))}
              <text
                className="fc-axis-value"
                x={innerW + 8}
                y={-6}
                textAnchor="start"
              >
                macro idx
              </text>
            </g>
          )}

          {/* x tick labels */}
          {xTicks.map((t, i) => (
            <g key={i} transform={`translate(${x(t)},${innerH})`}>
              <line className="axis-line" y1={0} y2={3} />
              <text className="fc-axis-month" y={16} textAnchor="middle">
                {t.toLocaleString("en-US", { month: "short", year: "2-digit" })}
              </text>
            </g>
          ))}
          <line className="axis-line" x1={0} y1={innerH} x2={innerW} y2={innerH} />

          {/* Confidence band behind the forecast line */}
          {data.fc.length > 1 && <path className="fc-band" d={bandPath} />}

          {/* Historical line */}
          <path className="fc-history-line" d={histPath} />

          {/* Forecast line (dashed) — append a connector from the last history point */}
          {data.hist.length > 0 && data.fc.length > 0 && (
            <path
              className="fc-forecast-line"
              d={`M${x(data.hist[data.hist.length - 1].date)},${y(
                data.hist[data.hist.length - 1].value
              )} L${x(data.fc[0].date)},${y(data.fc[0].value)}`}
            />
          )}
          <path className="fc-forecast-line" d={fcLinePath} />

          {/* Forecast dot markers */}
          {data.fc.map((d, i) => (
            <circle
              key={i}
              className="fc-forecast-dot"
              cx={x(d.date)}
              cy={y(d.value)}
              r={3}
              onMouseEnter={(e) =>
                setHover({
                  x: e.clientX,
                  y: e.clientY,
                  label: d.date.toLocaleString("en-US", { month: "short", year: "numeric" }),
                  value: fmtUSD(d.value, true),
                })
              }
              onMouseLeave={() => setHover(null)}
            />
          ))}

          {/* Prior-month reference */}
          {referenceValue > 0 && (
            <>
              <line
                className="fc-reference-line"
                x1={0}
                x2={innerW}
                y1={y(referenceValue)}
                y2={y(referenceValue)}
              />
              <text
                className="fc-axis-value"
                x={innerW - 6}
                y={y(referenceValue) - 4}
                textAnchor="end"
              >
                last actual · {fmtUSD(referenceValue, true)}
              </text>
            </>
          )}

          {/* Macro overlay line */}
          {showMacro && <path className="fc-macro-line" d={macroPath} />}
        </g>
      </svg>

      <div className="legend">
        <span><span className="swatch" /> actual volume</span>
        <span><span className="swatch dashed" /> forecast</span>
        <span><span className="swatch band" /> 90% confidence</span>
        <span><span className="swatch diverge" /> macro divergence window</span>
        {showMacro && <span><span className="swatch macro" /> macro index</span>}
      </div>

      {hover && (
        <div className="tooltip" style={{ left: hover.x + 10, top: hover.y + 10 }}>
          <div><span className="k">MONTH</span><span className="v">{hover.label}</span></div>
          <div><span className="k">FORECAST</span><span className="v">{hover.value}</span></div>
        </div>
      )}
    </div>
  );
}

/* -------------------------------------------------------------------------
   Helpers — aggregate across segments when the user picks "all"
   ------------------------------------------------------------------------- */

function aggregateByMonth(points: HistoryPoint[]): { date: Date; value: number }[] {
  const map = new Map<string, number>();
  for (const p of points) {
    const key = p.revenue_month.slice(0, 10);
    map.set(key, (map.get(key) ?? 0) + p.gross_volume);
  }
  return Array.from(map.entries())
    .map(([k, v]) => ({ date: new Date(k), value: v }))
    .sort((a, b) => a.date.getTime() - b.date.getTime());
}

function collapseMacroByMonth(
  acc: { date: Date; value: number }[],
  p: MacroPoint
): { date: Date; value: number }[] {
  const key = p.indicator_date.slice(0, 10);
  const idx = acc.findIndex((a) => a.date.toISOString().slice(0, 10) === key);
  if (idx === -1) {
    acc.push({ date: new Date(key), value: p.retail_sales_index });
  } else {
    // Average across segment_details for the same month.
    acc[idx].value = (acc[idx].value + p.retail_sales_index) / 2;
  }
  return acc;
}

function aggregateMacroBySegment(
  macro: MacroPoint[],
  seg: string
): { date: Date; value: number }[] {
  return macro
    .filter((m) => m.industry_segment === seg)
    .reduce(collapseMacroByMonth, [] as { date: Date; value: number }[])
    .sort((a, b) => a.date.getTime() - b.date.getTime());
}
