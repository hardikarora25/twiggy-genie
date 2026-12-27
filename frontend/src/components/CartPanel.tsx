import { ArrowRight, Clock3, Minus, Plus, ShoppingBag, Trash2 } from 'lucide-react'
import { money, rupees } from '../api'
import { estimateLabel } from '../delivery'
import type { Cart, Profile, Restaurant } from '../types'

type CartPanelProps = {
  cart: Cart
  profile: Profile | null
  restaurantsCache: Restaurant[]
  busy: boolean
  onQuantity: (dishId: string, quantity: number) => void
  onRemove: (dishId: string) => void
  onClear: () => void
  onCheckout: () => void
}

export function CartPanel({
  cart,
  profile,
  restaurantsCache,
  busy,
  onQuantity,
  onRemove,
  onClear,
  onCheckout,
}: CartPanelProps) {
  const itemCount = cart.lines.reduce((acc, line) => acc + line.quantity, 0)
  const restaurantName =
    (cart.restaurant_id && restaurantsCache.find((r) => r.id === cart.restaurant_id)?.name) ||
    cart.restaurant_id
  const budgetPaise = profile ? Math.round(profile.budget * 100) : 0
  const budgetPct = budgetPaise > 0 ? Math.min(100, Math.round((cart.totals.total_paise / budgetPaise) * 100)) : 0
  const overBudget = budgetPaise > 0 && cart.totals.total_paise > budgetPaise

  return (
    <aside className="cart-dock" aria-label="Your cart">
      <div className="cart-inner">
        <div className="cart-head">
          <div className="cart-head-title">
            <h2>Your cart</h2>
            <span className="cart-badge tabular">{itemCount}</span>
          </div>
          {cart.lines.length > 0 && (
            <button
              type="button"
              className="btn btn-ghost btn-sm"
              disabled={busy}
              onClick={onClear}
              aria-label="Clear cart"
            >
              <Trash2 size={14} /> Clear
            </button>
          )}
        </div>

        {!cart.lines.length ? (
          <div className="cart-empty">
            <div className="cart-empty-icon">
              <ShoppingBag size={22} />
            </div>
            <h3>Your cart is empty</h3>
            <p>Add dishes from Discover or ask Genie to build a meal within your preferences.</p>
          </div>
        ) : (
          <>
            {restaurantName && (
              <div className="cart-restaurant-bar">
                <span>Ordering from</span>
                <strong>{restaurantName}</strong>
              </div>
            )}

            <div className="cart-lines">
              {cart.lines.map((line) => (
                <div className="cart-line" key={line.dish_id}>
                  <div className="cart-line-info">
                    <strong>{line.name}</strong>
                    <span className="tabular">{money(line.unit_price_paise)} each</span>
                  </div>

                  <div className="cart-line-controls">
                    <div className="stepper">
                      <button
                        type="button"
                        disabled={busy}
                        aria-label={`Decrease ${line.name}`}
                        onClick={() =>
                          line.quantity === 1 ? onRemove(line.dish_id) : onQuantity(line.dish_id, line.quantity - 1)
                        }
                      >
                        <Minus size={13} />
                      </button>
                      <span className="tabular">{line.quantity}</span>
                      <button
                        type="button"
                        disabled={busy}
                        aria-label={`Increase ${line.name}`}
                        onClick={() => onQuantity(line.dish_id, line.quantity + 1)}
                      >
                        <Plus size={13} />
                      </button>
                    </div>
                    <strong className="cart-line-total tabular">{money(line.line_total_paise)}</strong>
                  </div>
                </div>
              ))}
            </div>

            {profile && budgetPaise > 0 && (
              <div className="budget-meter">
                <div className="budget-meter-head tabular">
                  <span>Budget usage</span>
                  <span>
                    {money(cart.totals.total_paise)} / {rupees(profile.budget)}
                  </span>
                </div>
                <div className="budget-track">
                  <div
                    className={`budget-fill ${overBudget ? 'over' : ''}`}
                    style={{ width: `${budgetPct}%` }}
                  />
                </div>
              </div>
            )}

            <div className="cart-bill">
              <div className="bill-rows tabular">
                <div>
                  <span>Item total</span>
                  <strong>{money(cart.totals.subtotal_paise)}</strong>
                </div>
                <div>
                  <span>Delivery fee</span>
                  <strong>{cart.totals.delivery_fee_paise ? money(cart.totals.delivery_fee_paise) : 'Free'}</strong>
                </div>
                <div>
                  <span>Taxes &amp; charges</span>
                  <strong>{cart.totals.tax_paise ? money(cart.totals.tax_paise) : '₹0'}</strong>
                </div>
                {cart.totals.discount_paise > 0 && (
                  <div>
                    <span>Discount</span>
                    <strong>-{money(cart.totals.discount_paise)}</strong>
                  </div>
                )}
              </div>

              <div className="bill-total tabular">
                <span>To pay</span>
                <strong>{money(cart.totals.total_paise)}</strong>
              </div>

              {cart.eta_minutes !== null && (
                <div className="eta-pill tabular">
                  <Clock3 size={15} />
                  <span>{estimateLabel(cart.eta_minutes, cart.eta_origin)}</span>
                </div>
              )}

              <button type="button" disabled={busy} className="btn btn-primary btn-wide" onClick={onCheckout}>
                Review &amp; Checkout <ArrowRight size={16} />
              </button>
            </div>
          </>
        )}
      </div>
    </aside>
  )
}
