import { afterEach, describe, expect, it, vi } from 'vitest'
import {
  ApiError,
  buildCatalogueQuery,
  extractCuisines,
  fetchDishes,
  fetchMenu,
  fetchRestaurants,
  formatPriceBand,
  formatSpice,
  friendlyError,
  getOrderStepIndex,
  money,
  request,
  rupees,
  SESSION_EXPIRED,
  streamChat,
} from './api'

afterEach(() => vi.unstubAllGlobals())

describe('API transport', () => {
  it('keeps bearer tokens in headers and handles structured failures', async () => {
    const fetcher = vi.fn().mockResolvedValue(
      new Response(JSON.stringify({ error: { code: 'budget_exceeded', message: 'Budget exceeded' } }), {
        status: 409,
        headers: { 'Content-Type': 'application/json' },
      }),
    )
    vi.stubGlobal('fetch', fetcher)
    await expect(request('/api/cart', 'test-token')).rejects.toMatchObject({
      status: 409,
      code: 'budget_exceeded',
    })
    expect(fetcher.mock.calls[0][1].headers.Authorization).toBe('Bearer test-token')
    expect(fetcher.mock.calls[0][0]).not.toContain('test-token')
  })

  it('parses split SSE frames and requires a final result', async () => {
    const body = { reply: 'Ready', events: [], cart: null }
    const encoded = new TextEncoder().encode(
      `event: delta\ndata: {"text":"Ready"}\n\nevent: done\ndata: ${JSON.stringify(body)}\n\n`,
    )
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(
        new Response(
          new ReadableStream({
            start(c) {
              c.enqueue(encoded.slice(0, 18))
              c.enqueue(encoded.slice(18))
              c.close()
            },
          }),
          { status: 200 },
        ),
      ),
    )
    const observed: string[] = []
    expect((await streamChat('token', 'hello', undefined, (event) => observed.push(event))).reply).toBe('Ready')
    expect(observed).toEqual(['delta', 'done'])
  })

  it('distinguishes failed login from expired sessions', () => {
    expect(friendlyError(new ApiError(401, 'unauthorized', 'Invalid email or password.'))).toBe(
      'Invalid email or password.',
    )
    expect(friendlyError(new ApiError(401, 'unauthorized', 'Valid bearer token required.'))).toContain(
      'session expired',
    )
  })

  it('surfaces interrupted streams safely', async () => {
    vi.stubGlobal(
      'fetch',
      vi.fn().mockResolvedValue(new Response('event: delta\ndata: {"text":"Hi"}\n\n', { status: 200 })),
    )
    await expect(streamChat('token', 'hi', undefined, () => {})).rejects.toBeInstanceOf(ApiError)
    expect(money(30000)).toContain('300')
    expect(rupees(450)).toContain('450')
  })

  it('handles CRLF split across stream chunks', async () => {
    const encoder = new TextEncoder()
    const chunks = ['event: done\r\ndata: {"reply":"Ready"}\r', '\n\r', '\n']
    const body = new ReadableStream({
      start(controller) {
        for (const chunk of chunks) controller.enqueue(encoder.encode(chunk))
        controller.close()
      },
    })
    vi.stubGlobal('fetch', vi.fn().mockResolvedValue(new Response(body)))
    await expect(streamChat('token', 'hello', undefined, () => {})).resolves.toMatchObject({ reply: 'Ready' })
  })

  it('expires only the current authenticated session on a 401', async () => {
    const dispatchEvent = vi.fn()
    vi.stubGlobal('window', { dispatchEvent })
    vi.stubGlobal('sessionStorage', { getItem: () => 'current-token' })
    vi.stubGlobal('fetch', vi.fn().mockImplementation(() => Promise.resolve(new Response('{}', { status: 401 }))))
    await expect(request('/api/auth/login', null)).rejects.toMatchObject({ status: 401 })
    await expect(request('/api/cart', 'old-token')).rejects.toMatchObject({ status: 401 })
    expect(dispatchEvent).not.toHaveBeenCalled()
    await expect(streamChat('current-token', 'hi', undefined, () => {})).rejects.toMatchObject({ status: 401 })
    expect(dispatchEvent).toHaveBeenCalledWith(expect.objectContaining({ type: SESSION_EXPIRED }))
  })
})

describe('Catalogue and order UI helpers', () => {
  it('builds catalogue query strings cleanly', () => {
    expect(buildCatalogueQuery({})).toBe('')
    expect(
      buildCatalogueQuery({
        q: ' dosa ',
        cuisine: 'South Indian',
        max_price: 300,
        max_eta_minutes: 30,
        min_rating: 4,
        available_only: true,
      }),
    ).toBe('?q=dosa&cuisine=South+Indian&max_price=300&max_eta_minutes=30&min_rating=4&available_only=true')
  })

  it('calls restaurant, dish, and menu endpoints with bearer auth', async () => {
    const fetcher = vi.fn().mockImplementation(() =>
      Promise.resolve(
        new Response(JSON.stringify([]), {
          status: 200,
          headers: { 'Content-Type': 'application/json' },
        }),
      ),
    )
    vi.stubGlobal('fetch', fetcher)
    await fetchRestaurants('tok-1', { cuisine: 'Chinese', available_only: true })
    await fetchDishes('tok-1', { max_price: 250 })
    await fetchMenu('tok-1', 'R001')
    expect(fetcher.mock.calls[0][0]).toBe('/api/restaurants?cuisine=Chinese&available_only=true')
    expect(fetcher.mock.calls[1][0]).toBe('/api/dishes?max_price=250')
    expect(fetcher.mock.calls[2][0]).toBe('/api/restaurants/R001/menu')
  })

  it('formats cuisines, spice levels, price bands, and order progress', () => {
    const cuisines = extractCuisines([
      {
        id: 'R1',
        name: 'A',
        city: 'Bengaluru',
        cuisine: 'South Indian',
        rating: 4.5,
        min_price: 100,
        eta_minutes: 20,
        is_open: true,
      },
      {
        id: 'R2',
        name: 'B',
        city: 'Bengaluru',
        cuisine: 'Chinese',
        rating: 4.2,
        min_price: 150,
        eta_minutes: 25,
        is_open: true,
      },
      {
        id: 'R3',
        name: 'C',
        city: 'Bengaluru',
        cuisine: 'South Indian',
        rating: 4.0,
        min_price: 120,
        eta_minutes: 22,
        is_open: true,
      },
    ])
    expect(cuisines).toEqual(['Chinese', 'South Indian'])
    expect(formatSpice(0)).toBe('Mild')
    expect(formatSpice(3)).toBe('Spicy')
    expect(formatPriceBand(2)).toBe('₹₹')
    expect(getOrderStepIndex('PREPARING')).toBe(2)
    expect(getOrderStepIndex('CANCELLED')).toBe(-1)
  })
})
