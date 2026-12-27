import { useCallback, useEffect, useRef, useState } from 'react'
import {
  Compass,
  LogOut,
  MapPin,
  Menu,
  MessageSquare,
  Package,
  ShoppingBag,
  SlidersHorizontal,
  X,
} from 'lucide-react'
import { ApiError, friendlyError, money, request, rupees, SESSION_EXPIRED, SESSION_TOKEN_KEY, streamChat } from './api'
import { estimateLabel } from './delivery'
import { AuthView } from './components/AuthView'
import { CartPanel } from './components/CartPanel'
import { DiscoverView } from './components/DiscoverView'
import { GenieView } from './components/GenieView'
import { BrandLogo } from './components/Icons'
import { OrdersView } from './components/OrdersView'
import { ProfileView } from './components/ProfileView'
import type { Cart, ChatHistory, ChatLimits, Order, Profile, Restaurant, ToolEvent, Turn } from './types'

type View = 'discover' | 'chat' | 'orders' | 'profile'

const defaultCart: Cart = {
  revision: 0,
  restaurant_id: null,
  lines: [],
  totals: { subtotal_paise: 0, tax_paise: 0, delivery_fee_paise: 0, discount_paise: 0, total_paise: 0 },
  eta_minutes: null,
}

const initialToken = () => sessionStorage.getItem(SESSION_TOKEN_KEY)

export default function App() {
  const [token, setToken] = useState<string | null>(initialToken)
  const [profile, setProfile] = useState<Profile | null>(null)
  const [view, setView] = useState<View>('discover')
  const [cart, setCart] = useState<Cart>(defaultCart)
  const [orders, setOrders] = useState<Order[]>([])
  const [ordersLoading, setOrdersLoading] = useState(false)
  const [turns, setTurns] = useState<Turn[]>([])
  const [limits, setLimits] = useState<ChatLimits>({})
  const [restaurantsCache, setRestaurantsCache] = useState<Restaurant[]>([])
  const [input, setInput] = useState('')
  const [busy, setBusy] = useState(false)
  const [error, setError] = useState('')
  const [sessionExpired, setSessionExpired] = useState(false)
  const [notice, setNotice] = useState('')
  const [streamText, setStreamText] = useState('')
  const [liveEvents, setLiveEvents] = useState<ToolEvent[]>([])
  const [mobileCart, setMobileCart] = useState(false)
  const [mobileMenu, setMobileMenu] = useState(false)
  const [invalidatedPreview, setInvalidatedPreview] = useState<string | null>(null)
  const [pendingPreviewId, setPendingPreviewId] = useState<string | null>(null)

  const timer = useRef<ReturnType<typeof setTimeout> | null>(null)

  const clearSession = useCallback((expired = false) => {
    sessionStorage.removeItem(SESSION_TOKEN_KEY)
    if (timer.current) clearTimeout(timer.current)
    setToken(null)
    setSessionExpired(expired)
    setProfile(null)
    setTurns([])
    setLimits({})
    setCart(defaultCart)
    setOrders([])
    setRestaurantsCache([])
    setError('')
    setNotice('')
    setInput('')
    setBusy(false)
    setStreamText('')
    setLiveEvents([])
    setMobileCart(false)
    setMobileMenu(false)
    setInvalidatedPreview(null)
    setPendingPreviewId(null)
  }, [])

  useEffect(() => {
    const expired = () => clearSession(true)
    window.addEventListener(SESSION_EXPIRED, expired)
    return () => window.removeEventListener(SESSION_EXPIRED, expired)
  }, [clearSession])

  const load = useCallback(async (t: string) => {
    setOrdersLoading(true)
    try {
      const [p, c, h, o] = await Promise.all([
        request<Profile>('/api/profile', t),
        request<Cart>('/api/cart', t),
        request<ChatHistory>('/api/chat/history', t),
        request<Order[]>('/api/orders', t),
      ])
      if (initialToken() !== t) return
      setProfile(p)
      setCart(c)
      setTurns(h.turns)
      setPendingPreviewId(h.pending_preview_id)
      setLimits(h.limits || {})
      setOrders(o)
    } catch (err) {
      if (initialToken() === t) {
        setError(friendlyError(err))
      }
    } finally {
      setOrdersLoading(false)
    }
  }, [])

  useEffect(() => {
    if (token) void load(token)
  }, [token, load])

  const logout = async () => {
    if (token) {
      try {
        await request('/api/auth/logout', token, { method: 'POST' })
      } catch {
        /* ignore network errors on logout */
      }
    }
    if (initialToken() === token) clearSession()
  }

  const auth = (value: string) => {
    sessionStorage.setItem(SESSION_TOKEN_KEY, value)
    setSessionExpired(false)
    setToken(value)
    setView('discover')
  }

  const refresh = async () => {
    if (!token) return
    const [c, o, h] = await Promise.all([
      request<Cart>('/api/cart', token),
      request<Order[]>('/api/orders', token),
      request<ChatHistory>('/api/chat/history', token),
    ])
    if (initialToken() !== token) return
    setCart(c)
    setOrders(o)
    setTurns(h.turns)
    setPendingPreviewId(h.pending_preview_id)
    setLimits(h.limits || {})
  }

  const send = async (message = input, previewId?: string) => {
    if (!token || busy || !message.trim()) return
    setBusy(true)
    setError('')
    setNotice('')
    setInvalidatedPreview(null)
    setStreamText('')
    setLiveEvents([])
    if (message === input) setInput('')
    let completed = false
    timer.current = setTimeout(
      () => setError('This is taking longer than usual. Genie is still working; please wait.'),
      25000,
    )
    try {
      const result = await streamChat(token, message, previewId, (event, data) => {
        if (initialToken() !== token) return
        if (event === 'delta') setStreamText((v) => v + (data as { text: string }).text)
        if (event === 'tool_start' || event === 'tool_end') {
          setLiveEvents((v) => {
            const item = data as ToolEvent
            return event === 'tool_start'
              ? [...v, item]
              : v.map((ev) => (ev.index === item.index ? item : ev))
          })
        }
        if (event === 'cart') setCart(data as Cart)
      })
      if (initialToken() !== token) return
      completed = true
      setStreamText('')
      if (result.error) setError(friendlyError(new ApiError(200, result.error.code, result.error.message)))
      await refresh()
    } catch (err) {
      if (initialToken() === token) {
        setError(friendlyError(err))
        try {
          await refresh()
        } catch {
          /* ignore refresh error */
        }
        if (!completed && message === input) setInput(message)
      }
    } finally {
      if (initialToken() === token) {
        if (timer.current) clearTimeout(timer.current)
        setBusy(false)
        setLiveEvents([])
      }
    }
  }

  const askGenie = (prompt: string) => {
    setView('chat')
    setMobileMenu(false)
    setMobileCart(false)
    void send(prompt)
  }

  const updateCart = async (path: string, method: string, body?: object) => {
    if (!token) return
    setBusy(true)
    setError('')
    setNotice('')
    setInvalidatedPreview(turns.at(-1)?.preview?.preview_id || null)
    try {
      const updated = await request<Cart>(path, token, {
        method,
        ...(body ? { body: JSON.stringify(body) } : {}),
      })
      setCart(updated)
      await refresh()
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setBusy(false)
    }
  }

  const newChat = async () => {
    if (!token || busy) return
    try {
      await request('/api/chat/new', token, { method: 'POST' })
      setTurns([])
      setPendingPreviewId(null)
      setLimits({})
      setInput('')
      setView('chat')
      setError('')
      setNotice('')
    } catch (err) {
      setError(friendlyError(err))
    }
  }

  const saveProfile = async (p: Profile) => {
    if (!token) return
    setError('')
    setNotice('')
    const saved = await request<Profile>('/api/profile', token, {
      method: 'PUT',
      body: JSON.stringify({
        city: p.city,
        address: p.address,
        diet: p.diet,
        allergens: p.allergens,
        budget: p.budget,
        delivery_lat: p.delivery_lat,
        delivery_lng: p.delivery_lng,
      }),
    })
    setProfile(saved)
    setInvalidatedPreview(turns.at(-1)?.preview?.preview_id || null)
    setNotice('Preferences saved.')
    try {
      await refresh()
    } catch {
      if (initialToken() === token) setError('Preferences saved. The cart could not be refreshed.')
    }
  }

  const track = async (id: string) => {
    if (!token) return
    setBusy(true)
    setError('')
    try {
      const order = await request<Order>(`/api/orders/${id}`, token)
      setOrders((list) => list.map((o) => (o.id === id ? order : o)))
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setBusy(false)
    }
  }

  const cancel = async (id: string) => {
    if (!token) return
    setBusy(true)
    setError('')
    try {
      const order = await request<Order>(`/api/orders/${id}/cancel`, token, { method: 'POST' })
      setOrders((list) => list.map((o) => (o.id === id ? order : o)))
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setBusy(false)
    }
  }

  if (!token) return <AuthView onAuth={auth} sessionExpired={sessionExpired} />

  const pending = [...turns].reverse().find((t) => t.preview)?.preview
  const pendingVisible = Boolean(
    pending &&
      turns.at(-1)?.preview?.preview_id === pending.preview_id &&
      pendingPreviewId === pending.preview_id &&
      pending.preview_id !== invalidatedPreview &&
      new Date(pending.expires_at) > new Date(),
  )

  const choose = (v: View) => {
    setView(v)
    setMobileMenu(false)
    setMobileCart(false)
    if (v === 'orders') void refresh().catch((err) => {
      if (initialToken() === token) setError(friendlyError(err))
    })
  }

  const itemCount = cart.lines.reduce((acc, line) => acc + line.quantity, 0)
  const activeOrdersCount = orders.filter((o) => !['DELIVERED', 'CANCELLED'].includes(o.status)).length
  const showCartDock = view === 'discover' || view === 'chat'

  const cartElement = (
    <CartPanel
      cart={cart}
      profile={profile}
      restaurantsCache={restaurantsCache}
      busy={busy}
      onQuantity={(id, n) => void updateCart(`/api/cart/items/${encodeURIComponent(id)}`, 'PATCH', { quantity: n })}
      onRemove={(id) => void updateCart(`/api/cart/items/${encodeURIComponent(id)}`, 'DELETE')}
      onClear={() => void updateCart('/api/cart', 'DELETE')}
      onCheckout={() => {
        setMobileCart(false)
        setView('chat')
        void send('Show my cart and checkout preview')
      }}
    />
  )

  return (
    <div className="app-shell">
      <header className="topbar">
        <button
          type="button"
          className="mobile-menu-btn"
          aria-label="Open menu"
          onClick={() => setMobileMenu(true)}
        >
          <Menu size={18} />
        </button>

        <button
          type="button"
          className="brand"
          onClick={() => choose('discover')}
          aria-label="Twiggy Genie Home"
        >
          <BrandLogo />
        </button>

        <nav className="topbar-nav" aria-label="Main navigation">
          <button
            type="button"
            className={`nav-tab ${view === 'discover' ? 'active' : ''}`}
            onClick={() => choose('discover')}
          >
            <Compass size={15} /> Discover
          </button>
          <button
            type="button"
            className={`nav-tab ${view === 'chat' ? 'active' : ''}`}
            onClick={() => choose('chat')}
          >
            <MessageSquare size={15} /> Genie chat
          </button>
          <button
            type="button"
            className={`nav-tab ${view === 'orders' ? 'active' : ''}`}
            onClick={() => choose('orders')}
          >
            <Package size={15} /> My orders
            {activeOrdersCount > 0 && <span className="nav-count tabular">{activeOrdersCount}</span>}
          </button>
          <button
            type="button"
            className={`nav-tab ${view === 'profile' ? 'active' : ''}`}
            onClick={() => choose('profile')}
          >
            <SlidersHorizontal size={15} /> Preferences
          </button>
        </nav>

        <div className="topbar-right">
          <button
            type="button"
            className="profile-chip"
            onClick={() => choose('profile')}
            title="Edit delivery & dietary preferences"
          >
            <MapPin size={14} />
            <span>
              {profile ? `${profile.city} · ${profile.diet} · ${rupees(profile.budget)}` : 'Loading…'}
            </span>
          </button>

          <button
            type="button"
            className="mobile-cart-btn"
            aria-label="Open cart"
            onClick={() => setMobileCart(true)}
          >
            <ShoppingBag size={18} />
            {itemCount > 0 && <b className="tabular">{itemCount}</b>}
          </button>

          <button
            type="button"
            className="btn btn-ghost btn-sm desktop-logout"
            onClick={() => void logout()}
          >
            <LogOut size={15} /> Log out
          </button>
        </div>
      </header>

      {(error || notice) && (
        <div className="banner-wrap">
          {error && (
            <div className="alert alert-error" role="alert">
              <span>{error}</span>
              <button type="button" onClick={() => setError('')} aria-label="Dismiss error">
                <X size={16} />
              </button>
            </div>
          )}
          {notice && (
            <div className="alert alert-success" role="status">
              <span>{notice}</span>
              <button type="button" onClick={() => setNotice('')} aria-label="Dismiss notice">
                <X size={16} />
              </button>
            </div>
          )}
        </div>
      )}

      <div className="workspace">
        <main className="workspace-main">
          {view === 'discover' ? (
            <DiscoverView
              token={token}
              profile={profile}
              cart={cart}
              busy={busy}
              restaurantsCache={restaurantsCache}
              onRestaurantsLoaded={setRestaurantsCache}
              onAddDish={(dishId) => void updateCart('/api/cart/items', 'POST', { dish_id: dishId, quantity: 1 })}
              onSetQuantity={(dishId, quantity) =>
                void updateCart(`/api/cart/items/${encodeURIComponent(dishId)}`, 'PATCH', { quantity })
              }
              onRemoveDish={(dishId) =>
                void updateCart(`/api/cart/items/${encodeURIComponent(dishId)}`, 'DELETE')
              }
              onAskGenie={askGenie}
              onError={setError}
            />
          ) : view === 'chat' ? (
            <GenieView
              profile={profile}
              turns={turns}
              limits={limits}
              input={input}
              busy={busy}
              streamText={streamText}
              liveEvents={liveEvents}
              pendingPreview={pending}
              pendingVisible={pendingVisible}
              onInputChange={setInput}
              onSend={(msg, pid) => void send(msg, pid)}
              onNewChat={() => void newChat()}
              onBrowse={() => choose('discover')}
            />
          ) : view === 'orders' ? (
            <OrdersView
              orders={orders}
              loading={ordersLoading}
              busy={busy}
              onTrack={(id) => void track(id)}
              onCancel={(id) => void cancel(id)}
              onBrowse={() => choose('discover')}
            />
          ) : profile ? (
            <ProfileView
              key={profile.user_id + profile.city + profile.budget + profile.diet}
              profile={profile}
              onSave={saveProfile}
              onError={setError}
            />
          ) : (
            <div className="page-wrap">
              <div className="skeleton-card">
                <div className="skeleton" style={{ height: 22, width: '35%' }} />
                <div className="skeleton" style={{ height: 180, width: '100%' }} />
              </div>
            </div>
          )}

          {showCartDock && itemCount > 0 && (
            <div className="mobile-cart-bar">
              <div>
                <strong className="tabular">
                  {itemCount} {itemCount === 1 ? 'item' : 'items'} · {money(cart.totals.total_paise)}
                </strong>
                <small>{cart.eta_minutes !== null ? estimateLabel(cart.eta_minutes, cart.eta_origin) : 'Ready to review'}</small>
              </div>
              <button type="button" className="btn btn-primary btn-sm" onClick={() => setMobileCart(true)}>
                View cart
              </button>
            </div>
          )}
        </main>

        {showCartDock && cartElement}
      </div>

      {mobileMenu && (
        <div className="mobile-nav-drawer">
          <button
            type="button"
            aria-label="Close menu"
            className="scrim"
            onClick={() => setMobileMenu(false)}
          />
          <div className="drawer-sheet left">
            <div style={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between', marginBottom: 18 }}>
              <BrandLogo />
              <button
                type="button"
                className="drawer-close-btn"
                aria-label="Close menu"
                onClick={() => setMobileMenu(false)}
              >
                <X size={16} />
              </button>
            </div>

            <nav style={{ display: 'grid', gap: 4 }}>
              <button
                type="button"
                className={`nav-tab ${view === 'discover' ? 'active' : ''}`}
                onClick={() => choose('discover')}
              >
                <Compass size={16} /> Discover
              </button>
              <button
                type="button"
                className={`nav-tab ${view === 'chat' ? 'active' : ''}`}
                onClick={() => choose('chat')}
              >
                <MessageSquare size={16} /> Genie chat
              </button>
              <button
                type="button"
                className={`nav-tab ${view === 'orders' ? 'active' : ''}`}
                onClick={() => choose('orders')}
              >
                <Package size={16} /> My orders
                {activeOrdersCount > 0 && <span className="nav-count tabular">{activeOrdersCount}</span>}
              </button>
              <button
                type="button"
                className={`nav-tab ${view === 'profile' ? 'active' : ''}`}
                onClick={() => choose('profile')}
              >
                <SlidersHorizontal size={16} /> Preferences
              </button>
            </nav>

            <div style={{ marginTop: 'auto', borderTop: '1px solid var(--border)', paddingTop: 14 }}>
              {profile && (
                <div style={{ fontSize: '0.8rem', color: 'var(--muted)', marginBottom: 10 }}>
                  <strong style={{ display: 'block', color: 'var(--ink)' }}>{profile.city}</strong>
                  <span>
                    {profile.diet} · {rupees(profile.budget)} budget
                  </span>
                </div>
              )}
              <button type="button" className="btn btn-outline btn-wide btn-sm" onClick={() => void logout()}>
                <LogOut size={14} /> Log out
              </button>
            </div>
          </div>
        </div>
      )}

      {mobileCart && (
        <div className="mobile-cart-drawer">
          <button
            type="button"
            className="scrim"
            aria-label="Close cart"
            onClick={() => setMobileCart(false)}
          />
          <div className="drawer-sheet right">
            <div style={{ display: 'flex', justifyContent: 'flex-end', padding: '12px 16px 0' }}>
              <button
                type="button"
                className="drawer-close-btn"
                onClick={() => setMobileCart(false)}
                aria-label="Close cart"
              >
                <X size={16} />
              </button>
            </div>
            {cartElement}
          </div>
        </div>
      )}
    </div>
  )
}
