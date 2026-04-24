export type Tier = "Critical" | "High" | "Medium" | "Low";

export interface ScoreRow {
  merchant_id: string;
  legal_name: string;
  dba_name: string;
  industry_segment: string;
  industry_segment_detail: string;
  merchant_state: string;
  attrition_probability: number;
  risk_tier: Tier;
  wow_change_pct: number | null;
  mom_change_pct: number | null;
  days_since_last_txn: number | null;
  held_batches_14d: number | null;
  contract_end_date: string | null;
  days_to_contract_end: number | null;
  liquidated_damages_amount: number | null;
  risk_reason_1: string | null;
  risk_reason_2: string | null;
  risk_reason_3: string | null;
}

export interface OverviewTotals {
  total_merchants: number;
  at_risk_merchants: number;
  at_risk_exposure: number;
  critical_merchants: number;
}

export interface TierSummary {
  risk_tier: Tier;
  merchant_count: number;
  liq_damages_exposure: number;
  avg_probability: number;
}

export interface StripDatum {
  merchant_id: string;
  attrition_probability: number;
  risk_tier: Tier;
  industry_segment: string;
}

export interface SegmentSeriesPoint {
  activity_date: string;
  industry_segment: string;
  at_risk_count: number;
}

export interface OverviewResponse {
  totals: OverviewTotals;
  by_tier: TierSummary[];
  strip: StripDatum[];
  segment_series: SegmentSeriesPoint[];
}

export interface VolumePoint {
  activity_date: string;
  gross_volume: number;
  txn_count: number;
  held_batch_count: number;
  any_batch_held: boolean;
}

export interface MerchantProfile {
  merchant_id: string;
  legal_name: string;
  dba_name: string;
  mcc_code: number;
  industry_segment: string;
  industry_segment_detail: string;
  city: string;
  state: string;
  pricing_tier: string;
  status: string;
  onboarding_date: string;
  contract_start_date: string;
  contract_end_date: string;
  liquidated_damages_amount: number;
  closure_date: string | null;
  tenure_months: number | null;
  contract_status: string | null;
  lifetime_gross_volume: number | null;
  lifetime_ncr_net_revenue: number | null;
  lifetime_txn_count: number | null;
  latest_wow_change_pct: number | null;
  latest_mom_change_pct: number | null;
  latest_alert_tier: string | null;
}

export interface MerchantDetailResponse {
  score: ScoreRow;
  profile: MerchantProfile;
  volume_history: VolumePoint[];
}
