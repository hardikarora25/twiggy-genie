import { RefreshCw, ShoppingBag, XCircle } from 'lucide-react'
import { ORDER_STEPS, getOrderStepIndex, money } from '../api'
import type { Order } from '../types'

type OrdersViewProps = {
  orders: Order[]
  loading: boolean
  busy: boolean
  onTrack: (id: string) => void
  onCancel: (id: string) => void
  onBrowse: () => void
}

export function OrdersView({ orders, loading, busy, onTrack, onCancel, onBrowse }: OrdersViewProps) {
  return (
    <section className="page-wrap">
      <div className="page-head">
        <h1>Your orders</h1>
        <p>Track simulated delivery progress or cancel orders before kitchen preparation starts.</p>
      </div>

      {loading ? (
        <div className="order-list">
          {Array.from({ length: 3 }).map((_, idx) => (
            <div className="skeleton-card" key={idx}>
              <div className="skeleton" style={{ height: 18, width: '35%' }} />
              <div className="skeleton" style={{ height: 14, width: '60%' }} />
              <div className="skeleton" style={{ height: 10, width: '100%' }} />
            </div>
          ))}
        </div>
      ) : !orders.length ? (
        <div className="empty-box">
          <ShoppingBag size={30} style={{ margin: '0 auto', color: 'var(--orange)' }} />
          <h3>No orders yet</h3>
          <p>Browse restaurants or ask Genie to prepare a checkout preview when you are ready.</p>
          <button type="button" className="btn btn-primary btn-sm" style={{ marginTop: 12 }} onClick={onBrowse}>
            Explore restaurants
          </button>
        </div>
      ) : (
        <div className="order-list">
          {orders.map((o) => {
            const stepIdx = getOrderStepIndex(o.status)
            const isCancelled = o.status === 'CANCELLED'
            const canCancel = o.status === 'PLACED' || o.status === 'ACCEPTED'
            return (
              <article className="order-card" key={o.id}>
                <div className="order-card-top">
                  <div>
                    <span className={`status-tag ${isCancelled ? 'closed' : 'open'}`}>
                      {o.status.replaceAll('_', ' ')}
                    </span>
                    <h3>{o.summary?.restaurant_name || o.restaurant_id}</h3>
                    <p className="order-meta">
                      {new Date(o.created_at).toLocaleString()}
                      {o.summary?.lines?.length
                        ? ` · ${o.summary.lines.map((l) => `${l.quantity} × ${l.name}`).join(', ')}`
                        : ''}
                    </p>
                    <code className="order-id">{o.id}</code>
                  </div>

                  <div className="order-right">
                    <span className="order-amount tabular">{money(o.total_paise)}</span>
                    <div className="order-actions">
                      <button
                        type="button"
                        className="btn btn-outline btn-sm"
                        disabled={busy}
                        onClick={() => onTrack(o.id)}
                      >
                        <RefreshCw size={13} /> Refresh status
                      </button>
                      {canCancel && (
                        <button
                          type="button"
                          className="btn btn-danger-ghost btn-sm"
                          disabled={busy}
                          onClick={() => onCancel(o.id)}
                        >
                          <XCircle size={14} /> Cancel order
                        </button>
                      )}
                    </div>
                  </div>
                </div>

                {!isCancelled && (
                  <div className="order-progress" aria-label={`Order progress: ${o.status}`}>
                    {ORDER_STEPS.map((step, idx) => (
                      <div className={`progress-step ${idx <= stepIdx ? 'done' : ''}`} key={step.key}>
                        <div className="progress-bar" />
                        <span>{step.label}</span>
                      </div>
                    ))}
                  </div>
                )}
              </article>
            )
          })}
        </div>
      )}
    </section>
  )
}
