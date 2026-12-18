export interface Metrics {
  requests: number | null
  errors: number | null
  rate_pct: number | null
  highest_p95_ms: number | null
  slowest: string | null
  coverage: number
  partial: boolean
}

export interface Dashboard {
  services: string[]
  snapshot: Record<string, Metrics>
  history: Record<string, Metrics>
  issues: string[]
  comparable: number
  windows: string[]
  signal: {
    service: string
    previous_rate: number
    current_rate: number
    previous_median_ms: number
    current_median_ms: number
  } | null
}

export async function fetchDashboard(service: string, signal: AbortSignal): Promise<Dashboard> {
  const query = service ? '?' + new URLSearchParams({ service }) : ''
  const response = await fetch('/api/dashboard' + query, { signal })
  if (response.status === 503) throw new Error('Usage data unavailable. Check the dataset and restart the server.')
  if (response.status === 404) throw new Error('Service unavailable. Select another service.')
  if (!response.ok) throw new Error('Could not load usage data. Please retry.')
  return response.json()
}
