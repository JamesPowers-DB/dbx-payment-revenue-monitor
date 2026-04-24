import { useEffect, useMemo, useState } from "react";
import type { ScoreRow, Tier, VolumePoint } from "../types";
import { fetchMerchantDetail, fetchMerchants } from "../api";
import { deltaClass, fmtPct, fmtProb, fmtUSD } from "../lib/format";
import { tierClass } from "../lib/tier";
import Sparkline from "./Sparkline";

interface Props {
  selectedId: string | null;
  onSelect: (id: string) => void;
}

type SortKey =
  | "attrition_probability"
  | "wow_change_pct"
  | "mom_change_pct"
  | "days_to_contract_end"
  | "liquidated_damages_amount"
  | "legal_name";

const TIER_FILTERS: (Tier | "All")[] = ["All", "Critical", "High", "Medium", "Low"];

export default function MerchantList({ selectedId, onSelect }: Props) {
  const [rows, setRows] = useState<ScoreRow[]>([]);
  const [tier, setTier] = useState<Tier | "All">("All");
  const [sortBy, setSortBy] = useState<SortKey>("attrition_probability");
  const [direction, setDirection] = useState<"asc" | "desc">("desc");
  const [loading, setLoading] = useState(true);
  const [sparks, setSparks] = useState<Record<string, VolumePoint[]>>({});

  useEffect(() => {
    let cancelled = false;
    setLoading(true);
    fetchMerchants({
      tier: tier === "All" ? undefined : tier,
      sort_by: sortBy,
      direction,
      limit: 200,
    })
      .then((r) => {
        if (!cancelled) setRows(r);
      })
      .finally(() => !cancelled && setLoading(false));
    return () => {
      cancelled = true;
    };
  }, [tier, sortBy, direction]);

  // Lazy-load 90-day volumes for the first 40 rows only — keeps the table fast.
  useEffect(() => {
    let cancelled = false;
    const targets = rows.slice(0, 40).filter((r) => !(r.merchant_id in sparks));
    if (!targets.length) return;
    Promise.all(
      targets.map((r) =>
        fetchMerchantDetail(r.merchant_id)
          .then((d) => [r.merchant_id, d.volume_history] as const)
          .catch(() => [r.merchant_id, [] as VolumePoint[]] as const)
      )
    ).then((results) => {
      if (cancelled) return;
      setSparks((prev) => {
        const next = { ...prev };
        for (const [id, vh] of results) next[id] = vh;
        return next;
      });
    });
    return () => {
      cancelled = true;
    };
    // intentionally only re-run when the row set changes
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [rows]);

  const header = useMemo(
    () => [
      { key: "legal_name" as SortKey, label: "Merchant" },
      { key: "attrition_probability" as SortKey, label: "P(close)", mono: true },
      { key: null, label: "Tier" },
      { key: "wow_change_pct" as SortKey, label: "WoW %", mono: true },
      { key: "mom_change_pct" as SortKey, label: "MoM %", mono: true },
      { key: null, label: "90-day volume" },
      { key: "days_to_contract_end" as SortKey, label: "To end", mono: true },
      { key: "liquidated_damages_amount" as SortKey, label: "Liq. damages", mono: true },
    ],
    []
  );

  function onSortClick(k: SortKey | null) {
    if (!k) return;
    if (k === sortBy) {
      setDirection(direction === "asc" ? "desc" : "asc");
    } else {
      setSortBy(k);
      setDirection(k === "legal_name" ? "asc" : "desc");
    }
  }

  return (
    <div className="panel flush">
      <div style={{ padding: "var(--s-4) var(--s-4) 0" }}>
        <div className="filters">
          <span className="lbl">Tier</span>
          {TIER_FILTERS.map((t) => (
            <button
              key={t}
              className={`filter-pill ${tier === t ? "active" : ""}`}
              onClick={() => setTier(t)}
            >
              {t}
            </button>
          ))}
          <span className="lbl" style={{ marginLeft: "auto" }}>
            {loading ? "LOADING…" : `${rows.length} MERCHANTS`}
          </span>
        </div>
      </div>
      <div style={{ maxHeight: 620, overflow: "auto" }}>
        <table className="merchants">
          <thead>
            <tr>
              {header.map((h) => {
                const active = h.key && h.key === sortBy;
                const cls = [
                  h.mono ? "mono" : "",
                  active ? (direction === "asc" ? "sort-asc" : "sort-desc") : "",
                ]
                  .filter(Boolean)
                  .join(" ");
                return (
                  <th key={h.label} className={cls} onClick={() => onSortClick(h.key ?? null)}>
                    {h.label}
                  </th>
                );
              })}
            </tr>
          </thead>
          <tbody>
            {rows.map((r) => {
              const isSel = r.merchant_id === selectedId;
              const volumes = sparks[r.merchant_id];
              return (
                <tr
                  key={r.merchant_id}
                  className={isSel ? "selected" : ""}
                  onClick={() => onSelect(r.merchant_id)}
                >
                  <td>
                    <div style={{ fontWeight: 500 }}>{r.legal_name}</div>
                    <div className="mono faint" style={{ fontSize: "var(--fs-tiny)" }}>
                      {r.merchant_id} · {r.industry_segment_detail} · {r.merchant_state}
                    </div>
                  </td>
                  <td className="mono">{fmtProb(r.attrition_probability)}</td>
                  <td>
                    <span className={`tier ${tierClass(r.risk_tier)}`}>{r.risk_tier}</span>
                  </td>
                  <td className={`mono ${deltaClass(r.wow_change_pct)}`}>
                    {fmtPct(r.wow_change_pct)}
                  </td>
                  <td className={`mono ${deltaClass(r.mom_change_pct)}`}>
                    {fmtPct(r.mom_change_pct)}
                  </td>
                  <td className="spark">
                    {volumes ? <Sparkline points={volumes} width={100} height={24} /> : null}
                  </td>
                  <td className="mono">
                    {r.days_to_contract_end != null ? `${r.days_to_contract_end}d` : "—"}
                  </td>
                  <td className="mono">{fmtUSD(r.liquidated_damages_amount)}</td>
                </tr>
              );
            })}
            {!loading && !rows.length && (
              <tr>
                <td colSpan={8} className="empty">
                  No merchants match the current filter.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
