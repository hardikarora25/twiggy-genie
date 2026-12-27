import { useCallback, useEffect, useMemo, useState } from 'react'
import {
  ArrowLeft,
  ArrowRight,
  Clock3,
  Flame,
  MessageSquare,
  Minus,
  Plus,
  Search,
  Star,
  Store,
  X,
} from 'lucide-react'
import {
  extractCuisines,
  fetchDishes,
  fetchMenu,
  fetchRestaurants,
  formatPriceBand,
  formatSpice,
  friendlyError,
  rupees,
} from '../api'
import { estimateLabel } from '../delivery'
import type { Cart, CatalogueQuery, Dish, MenuView, Profile, Restaurant } from '../types'
import { VegMark } from './Icons'

type BrowseMode = 'restaurants' | 'dishes'

type DiscoverViewProps = {
  token: string
  profile: Profile | null
  cart: Cart
  busy: boolean
  restaurantsCache: Restaurant[]
  onRestaurantsLoaded: (items: Restaurant[]) => void
  onAddDish: (dishId: string) => void
  onSetQuantity: (dishId: string, quantity: number) => void
  onRemoveDish: (dishId: string) => void
  onAskGenie: (prompt: string) => void
  onError: (msg: string) => void
}

export function DiscoverView({
  token,
  profile,
  cart,
  busy,
  restaurantsCache,
  onRestaurantsLoaded,
  onAddDish,
  onSetQuantity,
  onRemoveDish,
  onAskGenie,
  onError,
}: DiscoverViewProps) {
  const [mode, setMode] = useState<BrowseMode>('restaurants')
  const [search, setSearch] = useState('')
  const [debouncedSearch, setDebouncedSearch] = useState('')
  const [cuisine, setCuisine] = useState('')
  const [under300, setUnder300] = useState(false)
  const [fastDelivery, setFastDelivery] = useState(false)
  const [topRated, setTopRated] = useState(false)
  const [openOnly, setOpenOnly] = useState(true)

  const [restaurants, setRestaurants] = useState<Restaurant[]>([])
  const [dishes, setDishes] = useState<Dish[]>([])
  const [selectedMenu, setSelectedMenu] = useState<MenuView | null>(null)
  const [loadingList, setLoadingList] = useState(true)
  const [loadingMenu, setLoadingMenu] = useState(false)
  const [genieDraft, setGenieDraft] = useState('')
  const [showingClosedFallback, setShowingClosedFallback] = useState(false)

  useEffect(() => {
    const id = setTimeout(() => setDebouncedSearch(search), 220)
    return () => clearTimeout(id)
  }, [search])

  const loadCatalogue = useCallback(async () => {
    setLoadingList(true)
    const params: CatalogueQuery = {
      available_only: openOnly,
      limit: 60,
      ...(cuisine ? { cuisine } : {}),
      ...(under300 ? { max_price: 300 } : {}),
      ...(fastDelivery ? { max_eta_minutes: 30 } : {}),
      ...(topRated ? { min_rating: 4 } : {}),
      ...(debouncedSearch.trim() ? { q: debouncedSearch.trim() } : {}),
    }
    try {
      if (mode === 'restaurants') {
        let list = await fetchRestaurants(token, params)
        const noExtraFilters = !cuisine && !debouncedSearch && !under300 && !fastDelivery && !topRated
        if (list.length === 0 && openOnly && noExtraFilters) {
          list = await fetchRestaurants(token, { ...params, available_only: false })
          setShowingClosedFallback(list.length > 0)
          setOpenOnly(false)
        } else if (openOnly || !noExtraFilters) {
          setShowingClosedFallback(false)
        }
        setRestaurants(list)
        if (noExtraFilters) {
          onRestaurantsLoaded(list)
        }
      } else {
        let list = await fetchDishes(token, params)
        const noExtraFilters = !cuisine && !debouncedSearch && !under300 && !fastDelivery && !topRated
        if (list.length === 0 && openOnly && noExtraFilters) {
          list = await fetchDishes(token, { ...params, available_only: false })
          setShowingClosedFallback(list.length > 0)
          setOpenOnly(false)
        } else if (openOnly || !noExtraFilters) {
          setShowingClosedFallback(false)
        }
        setDishes(list)
      }
    } catch (err) {
      onError(friendlyError(err))
    } finally {
      setLoadingList(false)
    }
  }, [token, mode, cuisine, under300, fastDelivery, topRated, openOnly, debouncedSearch, onRestaurantsLoaded, onError])

  useEffect(() => {
    void loadCatalogue()
  }, [loadCatalogue, profile?.city, profile?.diet, profile?.allergens, profile?.budget])

  const openRestaurantMenu = async (restaurantId: string) => {
    setLoadingMenu(true)
    try {
      const menu = await fetchMenu(token, restaurantId)
      setSelectedMenu(menu)
    } catch (err) {
      onError(friendlyError(err))
    } finally {
      setLoadingMenu(false)
    }
  }

  const cuisines = useMemo(
    () => extractCuisines(restaurantsCache.length ? restaurantsCache : restaurants),
    [restaurantsCache, restaurants],
  )

  const restaurantNames = useMemo(() => {
    const map = new Map<string, string>()
    for (const r of restaurantsCache) map.set(r.id, r.name)
    for (const r of restaurants) map.set(r.id, r.name)
    return map
  }, [restaurantsCache, restaurants])

  const cartQty = (dishId: string) => cart.lines.find((line) => line.dish_id === dishId)?.quantity ?? 0

  const hasFilters = Boolean(search || cuisine || under300 || fastDelivery || topRated || (!openOnly && !showingClosedFallback))

  const resetFilters = () => {
    setSearch('')
    setDebouncedSearch('')
    setCuisine('')
    setUnder300(false)
    setFastDelivery(false)
    setTopRated(false)
    setShowingClosedFallback(false)
    setOpenOnly(true)
  }

  const renderDishCard = (dish: Dish, showRestaurantName = false) => {
    const qty = cartQty(dish.id)
    const rName = restaurantNames.get(dish.restaurant_id)
    return (
      <article className="dish-item-card" key={dish.id}>
        <div>
          <div className="dish-item-head">
            <div className="dish-badges">
              <VegMark vegType={dish.veg_type} />
              {dish.jain_friendly && <span className="tag-pill jain">Jain</span>}
              {dish.spice_level > 0 && (
                <span className="tag-pill">
                  <Flame size={11} style={{ display: 'inline', verticalAlign: '-1px', marginRight: 2 }} />
                  {formatSpice(dish.spice_level)}
                </span>
              )}
            </div>
            <span className="rating-badge tabular">
              <Star size={11} fill="currentColor" /> {dish.rating.toFixed(1)}
            </span>
          </div>

          <h3 className="dish-item-title">{dish.name}</h3>

          <div className="dish-item-sub">
            {showRestaurantName && rName && <span>{rName}</span>}
            {dish.cuisine && <span>{dish.cuisine}</span>}
            <span className="tabular">{estimateLabel(dish.eta_minutes, dish.eta_origin)}</span>
            {!dish.is_available && <span className="status-tag closed">Closed</span>}
          </div>

          {dish.allergens && dish.allergens.length > 0 && (
            <div className="dish-badges" style={{ marginTop: 8 }}>
              {dish.allergens.map((allergen) => (
                <span className="tag-pill allergen" key={allergen}>
                  Contains {allergen}
                </span>
              ))}
            </div>
          )}
        </div>

        <div className="dish-item-foot">
          <span className="dish-price tabular">{rupees(dish.price)}</span>
          {qty > 0 ? (
            <div className="stepper">
              <button
                type="button"
                disabled={busy}
                aria-label={`Decrease ${dish.name}`}
                onClick={() => (qty === 1 ? onRemoveDish(dish.id) : onSetQuantity(dish.id, qty - 1))}
              >
                <Minus size={14} />
              </button>
              <span className="tabular">{qty}</span>
              <button
                type="button"
                disabled={busy}
                aria-label={`Increase ${dish.name}`}
                onClick={() => onSetQuantity(dish.id, qty + 1)}
              >
                <Plus size={14} />
              </button>
            </div>
          ) : (
            <button
              type="button"
              className="btn btn-soft btn-sm"
              disabled={busy || !dish.is_available}
              onClick={() => onAddDish(dish.id)}
            >
              <Plus size={14} /> Add
            </button>
          )}
        </div>
      </article>
    )
  }

  return (
    <section className="discover-scroll">
      <form
        className="genie-quickbar"
        onSubmit={(e) => {
          e.preventDefault()
          if (!genieDraft.trim()) return
          const prompt = genieDraft.trim()
          setGenieDraft('')
          onAskGenie(prompt)
        }}
      >
        <span className="genie-quickbar-badge">
          <MessageSquare size={14} /> Genie
        </span>
        <input
          aria-label="Ask Genie from Discover"
          placeholder={`Ask Genie to order in ${profile?.city || 'your city'}…`}
          value={genieDraft}
          onChange={(e) => setGenieDraft(e.target.value)}
        />
        <button type="submit" className="btn btn-primary btn-sm" disabled={!genieDraft.trim()}>
          Ask Genie <ArrowRight size={14} />
        </button>
      </form>

      {selectedMenu || loadingMenu ? (
        <div>
          {loadingMenu ? (
            <div className="skeleton-card" style={{ marginBottom: 16 }}>
              <div className="skeleton" style={{ height: 22, width: '40%' }} />
              <div className="skeleton" style={{ height: 14, width: '65%' }} />
            </div>
          ) : (
            selectedMenu && (
              <>
                <div className="menu-header-card">
                  <div className="menu-header-top">
                    <div>
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        style={{ paddingLeft: 0 }}
                        onClick={() => setSelectedMenu(null)}
                      >
                        <ArrowLeft size={15} /> Back to restaurants
                      </button>
                      <h1>{selectedMenu.restaurant.name}</h1>
                      <div className="menu-meta-line">
                        <span>{selectedMenu.restaurant.cuisine}</span>
                        <span className="rating-badge tabular">
                          <Star size={11} fill="currentColor" /> {selectedMenu.restaurant.rating.toFixed(1)}
                        </span>
                        <span>Hours: {selectedMenu.restaurant.open_hours}</span>
                        <span>{formatPriceBand(selectedMenu.restaurant.price_band)}</span>
                        <span className={`status-tag ${selectedMenu.restaurant.is_open ? 'open' : 'closed'}`}>
                          {selectedMenu.restaurant.is_open ? 'Open now' : 'Closed'}
                        </span>
                      </div>
                    </div>

                    <button
                      type="button"
                      className="btn btn-outline btn-sm"
                      onClick={() =>
                        onAskGenie(`Suggest the best available dish from ${selectedMenu.restaurant.name} (${selectedMenu.restaurant.id})`)
                      }
                    >
                      <MessageSquare size={14} /> Ask Genie about menu
                    </button>
                  </div>
                </div>

                <div className="section-header">
                  <h2>Menu</h2>
                  <span>
                    {selectedMenu.dishes.length} {selectedMenu.dishes.length === 1 ? 'dish' : 'dishes'} matching your
                    diet &amp; allergens
                  </span>
                </div>

                {selectedMenu.dishes.length === 0 ? (
                  <div className="empty-box">
                    <h3>No compatible dishes here</h3>
                    <p>Your current dietary or allergen preferences exclude the items on this menu.</p>
                  </div>
                ) : (
                  <div className="dish-list-grid">{selectedMenu.dishes.map((dish) => renderDishCard(dish))}</div>
                )}
              </>
            )
          )}
        </div>
      ) : (
        <>
          <div className="discover-toolbar">
            <div className="discover-search-row">
              <div className="search-input-wrap">
                <Search size={17} />
                <input
                  aria-label="Search restaurants or dishes"
                  placeholder={
                    mode === 'restaurants'
                      ? `Search restaurants in ${profile?.city || 'your city'}…`
                      : `Search dishes in ${profile?.city || 'your city'}…`
                  }
                  value={search}
                  onChange={(e) => setSearch(e.target.value)}
                />
                {search && (
                  <button
                    type="button"
                    className="search-clear"
                    aria-label="Clear search"
                    onClick={() => {
                      setSearch('')
                      setDebouncedSearch('')
                    }}
                  >
                    <X size={15} />
                  </button>
                )}
              </div>

              <div className="mode-pills" role="tablist" aria-label="Browse mode">
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'restaurants'}
                  className={mode === 'restaurants' ? 'active' : ''}
                  onClick={() => setMode('restaurants')}
                >
                  Restaurants
                </button>
                <button
                  type="button"
                  role="tab"
                  aria-selected={mode === 'dishes'}
                  className={mode === 'dishes' ? 'active' : ''}
                  onClick={() => setMode('dishes')}
                >
                  Dishes
                </button>
              </div>
            </div>

            <div className="filter-row">
              <button
                type="button"
                className={`chip chip-accent ${under300 ? 'active' : ''}`}
                onClick={() => setUnder300((v) => !v)}
              >
                Under ₹300
              </button>
              <button
                type="button"
                className={`chip chip-accent ${fastDelivery ? 'active' : ''}`}
                onClick={() => setFastDelivery((v) => !v)}
              >
                Fast ≤30 min
              </button>
              <button
                type="button"
                className={`chip chip-accent ${topRated ? 'active' : ''}`}
                onClick={() => setTopRated((v) => !v)}
              >
                4.0+ ★
              </button>
              <button
                type="button"
                className={`chip ${openOnly ? 'active' : ''}`}
                onClick={() => {
                  setShowingClosedFallback(false)
                  setOpenOnly((v) => !v)
                }}
              >
                Open now
              </button>
              {cuisines.map((c) => (
                <button
                  type="button"
                  key={c}
                  className={`chip ${cuisine === c ? 'active' : ''}`}
                  onClick={() => setCuisine((prev) => (prev === c ? '' : c))}
                >
                  {c}
                </button>
              ))}
              {hasFilters && (
                <button type="button" className="btn btn-ghost btn-sm" onClick={resetFilters}>
                  Reset
                </button>
              )}
            </div>
          </div>

          <div className="section-header">
            <div>
              <h2>
                {mode === 'restaurants'
                  ? `Restaurants in ${profile?.city || 'your city'}`
                  : `Dishes in ${profile?.city || 'your city'}`}
              </h2>
              {showingClosedFallback && (
                <p style={{ fontSize: '0.76rem', color: 'var(--muted)', margin: '2px 0 0' }}>
                  No kitchens are open right now — showing all {profile?.city || 'city'} menus.
                </p>
              )}
            </div>
            {!loadingList && (
              <span className="tabular">
                {mode === 'restaurants'
                  ? `${restaurants.length} ${restaurants.length === 1 ? 'kitchen' : 'kitchens'}`
                  : `${dishes.length} ${dishes.length === 1 ? 'dish' : 'dishes'}`}
              </span>
            )}
          </div>

          {loadingList ? (
            <div className="catalogue-grid">
              {Array.from({ length: 6 }).map((_, idx) => (
                <div className="skeleton-card" key={idx}>
                  <div className="skeleton" style={{ height: 18, width: '68%' }} />
                  <div className="skeleton" style={{ height: 14, width: '42%' }} />
                  <div className="skeleton" style={{ height: 14, width: '85%' }} />
                </div>
              ))}
            </div>
          ) : mode === 'restaurants' ? (
            restaurants.length === 0 ? (
              <div className="empty-box">
                <Store size={28} />
                <h3>No matching restaurants</h3>
                <p>Try clearing a filter or ask Genie to find dishes matching your request.</p>
                <div style={{ display: 'flex', gap: 8, justifyContent: 'center', marginTop: 12 }}>
                  {hasFilters && (
                    <button type="button" className="btn btn-outline btn-sm" onClick={resetFilters}>
                      Reset filters
                    </button>
                  )}
                  <button
                    type="button"
                    className="btn btn-primary btn-sm"
                    onClick={() => onAskGenie('Suggest an available meal in my city')}
                  >
                    Ask Genie
                  </button>
                </div>
              </div>
            ) : (
              <div className="catalogue-grid">
                {restaurants.map((r) => (
                  <button type="button" className="rest-card" key={r.id} onClick={() => void openRestaurantMenu(r.id)}>
                    <div className="rest-card-top">
                      <div className="rest-card-title">
                        <h3>{r.name}</h3>
                        <span className="rest-cuisine">{r.cuisine}</span>
                      </div>
                      <span className="rating-badge tabular">
                        <Star size={11} fill="currentColor" /> {r.rating.toFixed(1)}
                      </span>
                    </div>

                    <div className="rest-card-meta tabular">
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4 }}>
                        <Clock3 size={13} /> {estimateLabel(r.eta_minutes, r.eta_origin)}
                      </span>
                      <span>·</span>
                      <span>From {rupees(r.min_price)}</span>
                      {r.price_band && (
                        <>
                          <span>·</span>
                          <span>{formatPriceBand(r.price_band)}</span>
                        </>
                      )}
                    </div>

                    <div className="rest-card-foot">
                      <span className={`status-tag ${r.is_open ? 'open' : 'closed'}`}>
                        {r.is_open ? 'Open now' : 'Closed'}
                      </span>
                      <span style={{ display: 'inline-flex', alignItems: 'center', gap: 4, fontWeight: 600 }}>
                        View menu <ArrowRight size={13} />
                      </span>
                    </div>
                  </button>
                ))}
              </div>
            )
          ) : dishes.length === 0 ? (
            <div className="empty-box">
              <h3>No matching dishes</h3>
              <p>Adjust your search or filters to see more dishes.</p>
              {hasFilters && (
                <button
                  type="button"
                  className="btn btn-outline btn-sm"
                  style={{ marginTop: 10 }}
                  onClick={resetFilters}
                >
                  Reset filters
                </button>
              )}
            </div>
          ) : (
            <div className="dish-list-grid">{dishes.map((dish) => renderDishCard(dish, true))}</div>
          )}
        </>
      )}
    </section>
  )
}
