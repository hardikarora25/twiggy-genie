import type { CatalogueQuery, ChatResult, Dish, MenuView, Restaurant } from './types'

export const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
export const SESSION_TOKEN_KEY = 'twiggy_token'
export const SESSION_EXPIRED = 'twiggy-session-expired'

function notifyExpiredSession(status: number, token: string | null) {
  if (status === 401 && token && typeof window !== 'undefined' &&
      sessionStorage.getItem(SESSION_TOKEN_KEY) === token) {
    window.dispatchEvent(new Event(SESSION_EXPIRED))
  }
}

export class ApiError extends Error {
  constructor(
    public status: number,
    public code: string,
    message: string,
  ) {
    super(message)
  }
}

export async function request<T>(path: string, token: string | null, init: RequestInit = {}): Promise<T> {
  const response = await fetch(`${API_BASE}${path}`, {
    ...init,
    headers: {
      ...(init.body ? { 'Content-Type': 'application/json' } : {}),
      ...(token ? { Authorization: `Bearer ${token}` } : {}),
      ...init.headers,
    },
    cache: 'no-store',
  })
  if (!response.ok) {
    notifyExpiredSession(response.status, token)
    let error: { error?: { code?: string; message?: string } } = {}
    try {
      error = await response.json()
    } catch {
      /* Non JSON upstream error */
    }
    throw new ApiError(
      response.status,
      error.error?.code || 'network_error',
      error.error?.message || `Request failed (${response.status})`,
    )
  }
  return response.status === 204 ? (undefined as T) : response.json()
}

export type StreamHandler = (event: string, data: unknown) => void

export async function streamChat(
  token: string,
  message: string,
  previewId: string | undefined,
  onEvent: StreamHandler,
  signal?: AbortSignal,
): Promise<ChatResult> {
  const response = await fetch(`${API_BASE}/api/chat/stream`, {
    method: 'POST',
    headers: {
      Authorization: `Bearer ${token}`,
      'Content-Type': 'application/json',
      Accept: 'text/event-stream',
    },
    body: JSON.stringify({ message, ...(previewId ? { preview_id: previewId } : {}) }),
    signal,
    cache: 'no-store',
  })
  if (!response.ok) {
    notifyExpiredSession(response.status, token)
    let error: { error?: { code?: string; message?: string } } = {}
    try {
      error = await response.json()
    } catch {
      /* Non JSON upstream error */
    }
    throw new ApiError(
      response.status,
      error.error?.code || 'chat_failed',
      error.error?.message || `Chat failed (${response.status})`,
    )
  }
  if (!response.body) throw new ApiError(0, 'stream_unavailable', 'Streaming is unavailable. Please retry.')
  const reader = response.body.getReader()
  const decoder = new TextDecoder()
  let buffer = ''
  let final: ChatResult | undefined
  while (true) {
    const { value, done } = await reader.read()
    if (done) break
    buffer = (buffer + decoder.decode(value, { stream: true })).replace(/\r\n/g, '\n')
    let end: number
    while ((end = buffer.indexOf('\n\n')) >= 0) {
      const frame = buffer.slice(0, end)
      buffer = buffer.slice(end + 2)
      const event = frame.match(/^event: (.+)$/m)?.[1]
      const raw = frame.match(/^data: (.+)$/m)?.[1]
      if (!event || !raw) continue
      let data: unknown
      try {
        data = JSON.parse(raw)
      } catch {
        continue
      }
      onEvent(event, data)
      if (event === 'done') final = data as ChatResult
      if (event === 'error') {
        throw new ApiError(
          0,
          (data as { code?: string }).code || 'stream_error',
          (data as { message?: string }).message || 'Chat interrupted',
        )
      }
    }
  }
  if (!final) {
    throw new ApiError(
      0,
      'stream_interrupted',
      'Connection ended early. Check your cart and order history before retrying.',
    )
  }
  return final
}

export function buildCatalogueQuery(params: CatalogueQuery): string {
  const search = new URLSearchParams()
  if (params.q?.trim()) search.set('q', params.q.trim())
  if (params.dish_q?.trim()) search.set('dish_q', params.dish_q.trim())
  if (params.cuisine?.trim()) search.set('cuisine', params.cuisine.trim())
  if (params.diet?.trim()) search.set('diet', params.diet.trim())
  if (params.max_price !== undefined) search.set('max_price', String(params.max_price))
  if (params.max_eta_minutes !== undefined) search.set('max_eta_minutes', String(params.max_eta_minutes))
  if (params.min_rating !== undefined && params.min_rating > 0) search.set('min_rating', String(params.min_rating))
  if (params.available_only !== undefined) search.set('available_only', String(params.available_only))
  if (params.limit !== undefined) search.set('limit', String(params.limit))
  const text = search.toString()
  return text ? `?${text}` : ''
}

export function fetchRestaurants(token: string, params: CatalogueQuery = {}): Promise<Restaurant[]> {
  return request<Restaurant[]>(`/api/restaurants${buildCatalogueQuery(params)}`, token)
}

export function fetchDishes(token: string, params: CatalogueQuery = {}): Promise<Dish[]> {
  return request<Dish[]>(`/api/dishes${buildCatalogueQuery(params)}`, token)
}

export function fetchMenu(token: string, restaurantId: string): Promise<MenuView> {
  return request<MenuView>(`/api/restaurants/${encodeURIComponent(restaurantId)}/menu`, token)
}

export const money = (paise: number) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: paise % 100 === 0 ? 0 : 2,
  }).format(paise / 100)

export const rupees = (amount: number) =>
  new Intl.NumberFormat('en-IN', {
    style: 'currency',
    currency: 'INR',
    maximumFractionDigits: 0,
  }).format(amount)

export const ORDER_STEPS = [
  { key: 'PLACED', label: 'Placed' },
  { key: 'ACCEPTED', label: 'Accepted' },
  { key: 'PREPARING', label: 'Preparing' },
  { key: 'OUT_FOR_DELIVERY', label: 'On the way' },
  { key: 'DELIVERED', label: 'Delivered' },
] as const

export function getOrderStepIndex(status: string): number {
  return ORDER_STEPS.findIndex((step) => step.key === status)
}

export function extractCuisines(restaurants: Restaurant[]): string[] {
  const seen = new Set<string>()
  for (const r of restaurants) {
    if (r.cuisine) seen.add(r.cuisine)
  }
  return Array.from(seen).sort((a, b) => a.localeCompare(b))
}

export function formatSpice(level: number): string {
  if (level <= 0) return 'Mild'
  if (level <= 2) return 'Medium'
  if (level === 3) return 'Spicy'
  return 'Extra spicy'
}

export function formatPriceBand(band?: number): string {
  if (!band || band <= 1) return '₹'
  if (band === 2) return '₹₹'
  return '₹₹₹'
}

export function friendlyError(error: unknown): string {
  const e = error as ApiError
  if (e?.code === 'rate_limited') return 'Genie is busy right now. Wait a moment, then try again.'
  if (e?.code === 'provider_timeout' || e?.code === 'turn_timeout') {
    return 'That took too long. Check your cart before retrying.'
  }
  if (e?.code === 'confirmation_stale' || e?.code === 'confirmation_expired') {
    return 'Your preview changed or expired. Request a fresh preview before ordering.'
  }
  if (e?.status === 401) {
    return /invalid email or password/i.test(e.message)
      ? 'Invalid email or password.'
      : 'Your session expired. Please sign in again.'
  }
  return e?.message || 'Something went wrong. Please try again.'
}
