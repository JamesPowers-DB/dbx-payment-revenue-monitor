import type {
  MerchantDetailResponse,
  OverviewResponse,
  ScoreRow,
  Tier,
} from "./types";

const API = "/api";

async function j<T>(path: string): Promise<T> {
  const res = await fetch(`${API}${path}`);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  return res.json();
}

export function fetchOverview(): Promise<OverviewResponse> {
  return j<OverviewResponse>("/overview");
}

export interface MerchantQuery {
  tier?: Tier;
  segment?: string;
  state?: string;
  sort_by?: string;
  direction?: "asc" | "desc";
  limit?: number;
}

export function fetchMerchants(q: MerchantQuery = {}): Promise<ScoreRow[]> {
  const params = new URLSearchParams();
  if (q.tier) params.set("tier", q.tier);
  if (q.segment) params.set("segment", q.segment);
  if (q.state) params.set("state", q.state);
  if (q.sort_by) params.set("sort_by", q.sort_by);
  if (q.direction) params.set("direction", q.direction);
  if (q.limit) params.set("limit", String(q.limit));
  const query = params.toString();
  return j<ScoreRow[]>(`/merchants${query ? `?${query}` : ""}`);
}

export function fetchMerchantDetail(id: string): Promise<MerchantDetailResponse> {
  return j<MerchantDetailResponse>(`/merchants/${encodeURIComponent(id)}`);
}

export async function logAction(
  merchantId: string,
  body: { action: string; note?: string; rep?: string }
): Promise<{ status: string; logged_at: string }> {
  const res = await fetch(`${API}/merchants/${encodeURIComponent(merchantId)}/action`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify(body),
  });
  if (!res.ok) throw new Error(`${res.status}`);
  return res.json();
}
