import type { MoversResponse, OverviewResponse } from "./types";

async function j<T>(path: string): Promise<T> {
  const res = await fetch(`/api${path}`);
  if (!res.ok) {
    const text = await res.text().catch(() => "");
    throw new Error(`${res.status} ${res.statusText}: ${text}`);
  }
  return res.json();
}

export function fetchOverview(): Promise<OverviewResponse> {
  return j<OverviewResponse>("/forecast/overview");
}

export function fetchMovers(limit = 10): Promise<MoversResponse> {
  return j<MoversResponse>(`/forecast/top-movers?limit=${limit}`);
}
