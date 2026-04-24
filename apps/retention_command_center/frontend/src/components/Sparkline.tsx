import { extent, max } from "d3-array";
import { scaleLinear, scaleTime } from "d3-scale";
import { area as d3Area, line as d3Line, curveMonotoneX } from "d3-shape";
import { useMemo } from "react";
import type { VolumePoint } from "../types";

interface Props {
  points: VolumePoint[];
  width?: number;
  height?: number;
  holdDots?: boolean;
}

/**
 * Minimal sparkline — line + faint area fill, with optional red dots on
 * days a batch was held. No axis, no grid; meant to sit in table rows or
 * the detail panel. Deliberately data-ink-heavy.
 */
export default function Sparkline({ points, width = 140, height = 32, holdDots = true }: Props) {
  const pathData = useMemo(() => {
    if (!points.length) return null;
    const parsed = points.map((p) => ({
      ...p,
      date: new Date(p.activity_date),
    }));
    const [minDate, maxDate] = extent(parsed, (d) => d.date) as [Date, Date];
    const maxY = (max(parsed, (d) => d.gross_volume) as number) || 1;

    const x = scaleTime().domain([minDate, maxDate]).range([0, width]);
    const y = scaleLinear().domain([0, maxY]).range([height, 0]).nice();

    const line = d3Line<typeof parsed[number]>()
      .x((d) => x(d.date))
      .y((d) => y(d.gross_volume))
      .curve(curveMonotoneX);

    const area = d3Area<typeof parsed[number]>()
      .x((d) => x(d.date))
      .y0(height)
      .y1((d) => y(d.gross_volume))
      .curve(curveMonotoneX);

    const linePath = line(parsed) || "";
    const areaPath = area(parsed) || "";
    const holds = parsed.filter((p) => p.any_batch_held).map((p) => ({
      x: x(p.date),
      y: y(p.gross_volume),
    }));

    return { linePath, areaPath, holds };
  }, [points, width, height]);

  if (!pathData) {
    return <svg width={width} height={height} />;
  }

  return (
    <svg viewBox={`0 0 ${width} ${height}`} width={width} height={height}>
      <path className="spark-area" d={pathData.areaPath} />
      <path className="spark-path" d={pathData.linePath} />
      {holdDots &&
        pathData.holds.map((p, i) => (
          <circle key={i} className="spark-hold-dot" cx={p.x} cy={p.y} r={1.8} />
        ))}
    </svg>
  );
}
