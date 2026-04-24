import { deltaClass, fmtPct, fmtUSD } from "../lib/format";
import type { MoverRow, MoversResponse } from "../types";

interface Props {
  data: MoversResponse | null;
}

function Block({ title, rows, showDelta }: { title: string; rows: MoverRow[]; showDelta: boolean }) {
  return (
    <div className="movers-block panel">
      <h3>{title}</h3>
      <table className="movers">
        <tbody>
          {rows.map((r) => (
            <tr key={r.merchant_id}>
              <td>
                <div className="name">{r.legal_name}</div>
                <div className="sub">
                  {r.merchant_id} · {r.industry_segment_detail} · {r.merchant_state}
                </div>
              </td>
              <td className="mono">{fmtUSD(r.recent_30d, true)}</td>
              {showDelta && (
                <td className={`mono ${deltaClass(r.delta_pct)}`}>{fmtPct(r.delta_pct)}</td>
              )}
            </tr>
          ))}
          {!rows.length && (
            <tr>
              <td colSpan={showDelta ? 3 : 2} className="empty">
                No data
              </td>
            </tr>
          )}
        </tbody>
      </table>
    </div>
  );
}

export default function MoversTable({ data }: Props) {
  if (!data) {
    return (
      <div className="movers-grid">
        <div className="panel loading">Loading…</div>
        <div className="panel loading">Loading…</div>
        <div className="panel loading">Loading…</div>
      </div>
    );
  }

  return (
    <div className="movers-grid">
      <Block title="Top merchants · trailing 30 days" rows={data.top_volume} showDelta={false} />
      <Block title="Top gainers · vs prior 30d" rows={data.gainers} showDelta={true} />
      <Block title="Top decliners · vs prior 30d" rows={data.decliners} showDelta={true} />
    </div>
  );
}
