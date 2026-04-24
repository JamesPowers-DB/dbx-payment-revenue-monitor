export interface HistoryPoint {
  revenue_month: string; // YYYY-MM-DD
  industry_segment: string;
  gross_volume: number;
  ncr_net_revenue: number;
}

export interface ForecastPoint {
  revenue_month: string;
  industry_segment: string;
  forecast_gross_volume: number;
  forecast_lower_bound: number | null;
  forecast_upper_bound: number | null;
  is_history: boolean;
}

export interface MacroPoint {
  indicator_date: string;
  industry_segment: string;
  industry_segment_detail: string;
  retail_sales_index: number;
  consumer_spending_index: number;
  yoy_change_pct: number | null;
  is_divergence_window: boolean;
}

export interface SummaryFields {
  mtd_volume: number | null;
  prior_month_volume: number | null;
  prior_year_volume: number | null;
  projected_month_end: number | null;
  projected_month_end_lower: number | null;
  projected_month_end_upper: number | null;
}

export interface OverviewResponse {
  summary: SummaryFields;
  history: HistoryPoint[];
  forecast: ForecastPoint[];
  macro: MacroPoint[];
}

export interface MoverRow {
  merchant_id: string;
  legal_name: string;
  industry_segment: string;
  industry_segment_detail: string;
  merchant_state: string;
  recent_30d: number;
  prior_30d: number;
  delta_volume: number;
  delta_pct: number | null;
}

export interface MoversResponse {
  top_volume: MoverRow[];
  gainers: MoverRow[];
  decliners: MoverRow[];
}
