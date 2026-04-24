import { scaleLinear } from "d3-scale";
import { useMemo, useState } from "react";
import type { StripDatum } from "../types";
import { hashSeed, tierColor } from "../lib/tier";
import { fmtProb } from "../lib/format";

interface Props {
  data: StripDatum[];
  width?: number;
  height?: number;
  referenceAt?: number; // dashed vertical line, default 0.5
  onSelect?: (merchantId: string) => void;
}

/**
 * Strip plot: one dot per merchant along the attrition_probability axis,
 * jittered vertically so overlapping dots remain readable. Reference
 * dashed line at `referenceAt` (default 0.5) tells the viewer where
 * "high risk" starts.
 *
 * No chart library — d3-scale produces the x/y values; React writes SVG.
 */
export default function StripPlot({
  data,
  width = 960,
  height = 150,
  referenceAt = 0.5,
  onSelect,
}: Props) {
  const margin = { top: 14, right: 16, bottom: 26, left: 16 };
  const innerW = width - margin.left - margin.right;
  const innerH = height - margin.top - margin.bottom;

  const x = useMemo(() => scaleLinear().domain([0, 1]).range([0, innerW]), [innerW]);

  const [hover, setHover] = useState<{ x: number; y: number; d: StripDatum } | null>(null);

  const ticks = [0, 0.25, 0.5, 0.75, 1];

  return (
    <div className="chart-wrap">
      <svg viewBox={`0 0 ${width} ${height}`} role="img" aria-label="Attrition probability strip plot">
        <g transform={`translate(${margin.left},${margin.top})`}>
          {/* x-axis baseline */}
          <line className="axis-line" x1={0} y1={innerH} x2={innerW} y2={innerH} />

          {/* tick labels */}
          {ticks.map((t) => (
            <g key={t} transform={`translate(${x(t)}, ${innerH})`}>
              <line className="axis-line" y1={0} y2={4} />
              <text className="axis-tick" y={16} textAnchor="middle">
                {t.toFixed(2)}
              </text>
            </g>
          ))}

          {/* reference line at the high-risk threshold */}
          <line
            className="reference"
            x1={x(referenceAt)}
            x2={x(referenceAt)}
            y1={-4}
            y2={innerH}
          />
          <text
            className="reference-label"
            x={x(referenceAt) + 4}
            y={-2}
          >
            high-risk threshold {referenceAt.toFixed(2)}
          </text>

          {/* dots */}
          {data.map((d) => {
            const jitter = hashSeed(d.merchant_id);
            const cy = innerH * 0.15 + jitter * innerH * 0.7;
            const cx = x(d.attrition_probability);
            return (
              <circle
                key={d.merchant_id}
                className="strip-dot"
                cx={cx}
                cy={cy}
                r={3.2}
                fill={tierColor(d.risk_tier)}
                fillOpacity={0.78}
                onMouseEnter={(e) => setHover({ x: e.clientX, y: e.clientY, d })}
                onMouseLeave={() => setHover(null)}
                onClick={() => onSelect && onSelect(d.merchant_id)}
                style={{ cursor: onSelect ? "pointer" : "default" }}
              />
            );
          })}

          {/* axis caption */}
          <text className="axis-label" x={innerW} y={innerH + 22} textAnchor="end">
            attrition probability →
          </text>
        </g>
      </svg>

      {hover && (
        <div
          className="tooltip"
          style={{
            left: hover.x + 10,
            top: hover.y + 10,
          }}
        >
          <div>
            <span className="k">MERCHANT</span>
            <span className="v">{hover.d.merchant_id}</span>
          </div>
          <div>
            <span className="k">P(CLOSE)</span>
            <span className="v">{fmtProb(hover.d.attrition_probability)}</span>
          </div>
          <div>
            <span className="k">TIER</span>
            <span className="v">{hover.d.risk_tier}</span>
          </div>
          <div>
            <span className="k">SEGMENT</span>
            <span className="v">{hover.d.industry_segment}</span>
          </div>
        </div>
      )}
    </div>
  );
}
