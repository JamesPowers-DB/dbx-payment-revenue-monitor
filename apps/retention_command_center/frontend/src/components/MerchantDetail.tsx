import { useEffect, useState } from "react";
import { fetchMerchantDetail, logAction } from "../api";
import { deltaClass, fmtDate, fmtInt, fmtPct, fmtProb, fmtUSD } from "../lib/format";
import { tierClass } from "../lib/tier";
import type { MerchantDetailResponse } from "../types";
import Sparkline from "./Sparkline";

interface Props {
  merchantId: string | null;
}

type LogEntry = { ts: string; text: string };

export default function MerchantDetail({ merchantId }: Props) {
  const [data, setData] = useState<MerchantDetailResponse | null>(null);
  const [log, setLog] = useState<LogEntry[]>([]);
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    if (!merchantId) return;
    setData(null);
    setLog([]);
    fetchMerchantDetail(merchantId).then(setData).catch(() => setData(null));
  }, [merchantId]);

  if (!merchantId) {
    return (
      <div className="panel detail">
        <div className="empty">Select a merchant to review their risk profile and take action.</div>
      </div>
    );
  }

  if (!data) {
    return (
      <div className="panel detail">
        <div className="loading">Loading {merchantId}…</div>
      </div>
    );
  }

  const { score, profile, volume_history } = data;

  async function takeAction(action: string, label: string) {
    if (!merchantId || busy) return;
    setBusy(true);
    try {
      const res = await logAction(merchantId, { action });
      setLog((L) => [
        { ts: res.logged_at.slice(11, 19) + "Z", text: label },
        ...L,
      ]);
    } finally {
      setBusy(false);
    }
  }

  const reasons = [score.risk_reason_1, score.risk_reason_2, score.risk_reason_3].filter(
    (r): r is string => !!r
  );

  return (
    <div className="panel detail">
      <div className="heading">
        <div className="name">{score.legal_name}</div>
        <div className="meta">
          {score.merchant_id} · {score.industry_segment_detail} · {score.merchant_state}
          {"  ·  "}
          <span className={`tier ${tierClass(score.risk_tier)}`}>{score.risk_tier}</span>
        </div>
      </div>

      {volume_history.length > 0 && (
        <>
          <div className="upper dim" style={{ marginBottom: 6 }}>
            90-day daily gross volume
          </div>
          <Sparkline points={volume_history} width={320} height={64} />
          <div className="mono faint" style={{ fontSize: "var(--fs-tiny)", marginTop: 4 }}>
            red dots = batch held · area fills to zero baseline
          </div>
        </>
      )}

      <div className="facts">
        <div className="fact">
          <span className="k">P(close)</span>
          <span className="v">{fmtProb(score.attrition_probability)}</span>
        </div>
        <div className="fact">
          <span className="k">WoW volume</span>
          <span className={`v ${deltaClass(score.wow_change_pct)}`}>
            {fmtPct(score.wow_change_pct)}
          </span>
        </div>
        <div className="fact">
          <span className="k">MoM volume</span>
          <span className={`v ${deltaClass(score.mom_change_pct)}`}>
            {fmtPct(score.mom_change_pct)}
          </span>
        </div>
        <div className="fact">
          <span className="k">Days since last txn</span>
          <span className="v">{score.days_since_last_txn ?? "—"}</span>
        </div>
        <div className="fact">
          <span className="k">Held batches (14d)</span>
          <span className="v">{score.held_batches_14d ?? 0}</span>
        </div>
        <div className="fact">
          <span className="k">Tenure</span>
          <span className="v">
            {profile.tenure_months != null
              ? `${Math.round(profile.tenure_months)} mo`
              : "—"}
          </span>
        </div>
        <div className="fact">
          <span className="k">Contract ends</span>
          <span className="v">{fmtDate(score.contract_end_date)}</span>
        </div>
        <div className="fact">
          <span className="k">Liq. damages</span>
          <span className="v">{fmtUSD(score.liquidated_damages_amount)}</span>
        </div>
        <div className="fact">
          <span className="k">Lifetime volume</span>
          <span className="v">{fmtUSD(profile.lifetime_gross_volume, true)}</span>
        </div>
        <div className="fact">
          <span className="k">Lifetime txn count</span>
          <span className="v">{fmtInt(profile.lifetime_txn_count)}</span>
        </div>
      </div>

      {reasons.length > 0 && (
        <div className="reasons">
          <div className="upper dim" style={{ marginBottom: "var(--s-2)" }}>
            Top risk signals
          </div>
          <ol>
            {reasons.map((r, i) => (
              <li key={i}>
                <span className="idx">{String(i + 1).padStart(2, "0")}</span>
                <span>{r}</span>
              </li>
            ))}
          </ol>
        </div>
      )}

      <div className="actions">
        <button
          className="action-btn danger"
          disabled={busy}
          onClick={() => takeAction("hold_batches", "Hold next batch requested")}
        >
          Hold batches
        </button>
        <button
          className="action-btn"
          disabled={busy}
          onClick={() => takeAction("flag_review", "Flagged for review")}
        >
          Flag for review
        </button>
        <button
          className="action-btn"
          disabled={busy}
          onClick={() => takeAction("assign_rep", "Assigned to retention rep")}
        >
          Assign retention rep
        </button>
      </div>

      {log.length > 0 && (
        <div className="activity-log">
          <div className="upper">Session activity</div>
          <ul>
            {log.map((e, i) => (
              <li key={i}>
                <span className="ts">{e.ts}</span>
                {e.text}
              </li>
            ))}
          </ul>
        </div>
      )}
    </div>
  );
}
