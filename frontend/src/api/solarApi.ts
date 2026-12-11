import type {
  DataOrigin,
  DiscomOverviewResponse,
  LocationsResponse,
  ModelCardResponse,
  PlanQuery,
  RulesResponse,
  SolarCalculateRequest,
  SolarCalculateResponse,
} from '../types/solar'

export class ApiError extends Error {
  readonly status: number
  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function fetchJson<T>(url: string, init?: RequestInit): Promise<T> {
  let res: Response
  try {
    res = await fetch(url, init)
  } catch {
    throw new ApiError('offline', 0)
  }
  if (!res.ok) {
    let body: { detail?: unknown } | null = null
    try {
      body = await res.json()
    } catch {
      body = null
    }
    // No JSON body means the API itself never answered: a static host (404) or a dev proxy whose
    // backend is stopped (500/502/503/504). Treat that as offline so the labelled sample is shown.
    if (body === null && [404, 500, 502, 503, 504].includes(res.status)) throw new ApiError('offline', res.status)
    let detail = `The calculator returned an error (HTTP ${res.status}).`
    if (typeof body?.detail === 'string') detail = body.detail
    else if (Array.isArray(body?.detail) && body.detail[0]?.msg) detail = String(body.detail[0].msg)
    throw new ApiError(detail, res.status)
  }
  return res.json() as Promise<T>
}

export interface WithOrigin<T> {
  data: T
  origin: DataOrigin
}

/** Try the live API; if the backend is not running, fall back to bundled sample data (labelled). */
async function withFallback<T>(
  live: () => Promise<T>,
  sample: () => Promise<{ default: unknown }>,
): Promise<WithOrigin<T>> {
  try {
    return { data: await live(), origin: 'live' }
  } catch (err) {
    if (err instanceof ApiError && err.message === 'offline') {
      // Samples load only when needed, so they never weigh down a live session
      return { data: (await sample()).default as T, origin: 'sample' }
    }
    throw err
  }
}

export function toRequest(q: PlanQuery): SolarCalculateRequest {
  return {
    location: q.city,
    consumer_category: q.connection,
    sanctioned_load_kw: q.load,
    phase: q.phase,
    ...(q.mode === 'bill' ? { monthly_bill_inr: q.amount } : { monthly_consumption_kwh: q.amount }),
    ...(q.size ? { proposed_capacity_kw: q.size } : {}),
    ...(q.roof ? { available_roof_area_sqft: q.roof } : {}),
  }
}

export const solarApi = {
  calculate: (q: PlanQuery) =>
    withFallback<SolarCalculateResponse>(
      () =>
        fetchJson<SolarCalculateResponse>('/api/v1/solar/calculate', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify(toRequest(q)),
        }),
      () => import('../data/samplePlan.json'),
    ),
  rules: () => withFallback<RulesResponse>(() => fetchJson<RulesResponse>('/api/v1/solar/rules'), () => import('../data/sampleRules.json')),
  locations: () =>
    withFallback<LocationsResponse>(
      () => fetchJson<LocationsResponse>('/api/v1/solar/locations'),
      () => import('../data/sampleLocations.json'),
    ),
  discom: () =>
    withFallback<DiscomOverviewResponse>(
      () => fetchJson<DiscomOverviewResponse>('/api/v1/solar/discom-overview'),
      () => import('../data/sampleDiscom.json'),
    ),
  modelCard: () =>
    withFallback<ModelCardResponse>(
      () => fetchJson<ModelCardResponse>('/api/v1/solar/model-card'),
      () => import('../data/sampleModelCard.json'),
    ),
}

export const SAMPLE_PLAN_QUERY: PlanQuery = {
  city: 'bhubaneswar',
  mode: 'bill',
  amount: 1550,
  load: 3,
  connection: 'Domestic',
  phase: '1-Phase',
}
