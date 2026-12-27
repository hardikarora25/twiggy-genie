import { useEffect, useRef } from 'react'
import {
  ArrowRight,
  ChevronDown,
  Clock3,
  Plus,
  RotateCcw,
  Send,
  SlidersHorizontal,
  Star,
  Store,
} from 'lucide-react'
import { money, rupees } from '../api'
import { estimateLabel } from '../delivery'
import type { ChatLimits, Dish, Preview, Profile, Restaurant, ToolEvent, Turn } from '../types'
import { VegMark } from './Icons'

const starterPrompts = [
  'Something spicy under ₹300',
  'A light Jain lunch',
  'Dinner without peanuts',
  'Fastest meal under 30 min',
]

function ToolTrace({ events }: { events: ToolEvent[] }) {
  if (!events.length) return null
  return (
    <details className="tool-trace">
      <summary>
        <SlidersHorizontal size={13} />
        <span>
          MCP activity · {events.length} tool call{events.length === 1 ? '' : 's'}
        </span>
        <ChevronDown size={14} />
      </summary>
      <div className="tool-list">
        {events.map((event, i) => {
          const dotClass = event.status === 'error' ? 'err' : event.status === 'ok' ? 'ok' : ''
          return (
            <div className="tool-row" key={`${event.tool}-${event.index}-${i}`}>
              <span className={`tool-dot ${dotClass}`} />
              <code>{event.tool}</code>
              <small>{event.status === 'error' ? event.code || 'error' : event.status || 'running'}</small>
            </div>
          )
        })}
      </div>
    </details>
  )
}

function ChatRestaurantCards({
  restaurants,
  onSelect,
}: {
  restaurants: Restaurant[]
  onSelect: (r: Restaurant) => void
}) {
  return (
    <div className="chat-cards-row">
      {restaurants.slice(0, 4).map((r) => (
        <button type="button" className="chat-rest-btn" key={r.id} onClick={() => onSelect(r)}>
          <div>
            <strong>{r.name}</strong>
            <small className="tabular">
              {r.cuisine} · ★ {r.rating.toFixed(1)} · {estimateLabel(r.eta_minutes, r.eta_origin)} · From {rupees(r.min_price)}
            </small>
          </div>
          <ArrowRight size={15} style={{ color: 'var(--orange)', flexShrink: 0 }} />
        </button>
      ))}
    </div>
  )
}

function ChatDishCards({
  options,
  onSelect,
}: {
  options: Dish[]
  onSelect: (dish: Dish) => void
}) {
  return (
    <div className="chat-cards-row">
      {options.map((d) => (
        <article className="dish-card" key={d.id}>
          <div className="dish-card-top">
            <span style={{ display: 'inline-flex', alignItems: 'center', gap: 6 }}>
              <VegMark vegType={d.veg_type} />
              <span className="tabular">{estimateLabel(d.eta_minutes, d.eta_origin)}</span>
            </span>
            <span className="tabular" style={{ display: 'inline-flex', alignItems: 'center', gap: 3, fontWeight: 700 }}>
              <Star size={11} fill="currentColor" style={{ color: 'var(--green)' }} /> {d.rating.toFixed(1)}
            </span>
          </div>
          <h3>{d.name}</h3>
          <div className="dish-card-bottom">
            <strong className="tabular">{rupees(d.price)}</strong>
            <button
              type="button"
              className="btn btn-soft btn-sm"
              aria-label={`Ask Genie to add ${d.name}`}
              onClick={() => onSelect(d)}
            >
              <Plus size={14} /> Add
            </button>
          </div>
        </article>
      ))}
    </div>
  )
}

function PreviewCard({
  preview,
  onApprove,
  onReject,
  busy,
}: {
  preview: Preview
  onApprove: (id: string) => void
  onReject: (id: string) => void
  busy: boolean
}) {
  const s = preview.summary
  return (
    <div className="preview-card">
      <div className="preview-head">
        <span className="preview-badge">
          {preview.stage === 2 ? 'SECOND APPROVAL REQUIRED' : 'ORDER PREVIEW'}
        </span>
        <span className="preview-timer tabular">
          <Clock3 size={13} /> Expires{' '}
          {new Date(preview.expires_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </span>
      </div>

      <h3>{s.restaurant_name}</h3>
      <p className="preview-sub">
        {s.address || 'Saved delivery city'} · {estimateLabel(s.eta_minutes, s.eta_origin)}
      </p>

      <div className="preview-lines">
        {s.lines.map((l) => (
          <div key={l.dish_id}>
            <span>
              {l.quantity} × {l.name}
            </span>
            <strong className="tabular">{money(l.line_total_paise)}</strong>
          </div>
        ))}
      </div>

      <div className="preview-total">
        <span>Total payable</span>
        <strong className="tabular">{money(s.totals.total_paise)}</strong>
      </div>

      {preview.stage === 2 && (
        <p className="high-value-note">
          Orders above ₹2,000 require a second explicit approval before placement.
        </p>
      )}

      <div className="preview-actions">
        <button
          type="button"
          className="btn btn-primary"
          disabled={busy}
          onClick={() => onApprove(preview.preview_id)}
        >
          {preview.stage === 2 ? 'Approve again' : 'Yes, place order'}
          <ArrowRight size={15} />
        </button>
        <button
          type="button"
          className="btn btn-outline"
          disabled={busy}
          onClick={() => onReject(preview.preview_id)}
        >
          No, cancel
        </button>
      </div>
    </div>
  )
}

type GenieViewProps = {
  profile: Profile | null
  turns: Turn[]
  limits: ChatLimits
  input: string
  busy: boolean
  streamText: string
  liveEvents: ToolEvent[]
  pendingPreview: Preview | undefined
  pendingVisible: boolean
  onInputChange: (value: string) => void
  onSend: (message?: string, previewId?: string) => void
  onNewChat: () => void
  onBrowse: () => void
}

export function GenieView({
  profile,
  turns,
  limits,
  input,
  busy,
  streamText,
  liveEvents,
  pendingPreview,
  pendingVisible,
  onInputChange,
  onSend,
  onNewChat,
  onBrowse,
}: GenieViewProps) {
  const endRef = useRef<HTMLDivElement>(null)

  useEffect(() => {
    endRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [turns, streamText])

  return (
    <section className="chat-panel">
      <div className="chat-subbar">
        <div className="chat-subbar-left">
          <strong>Genie Assistant</strong>
          {profile && (
            <>
              <span className="tag-pill">{profile.city}</span>
              <span className="tag-pill">{limits.diet || profile.diet}</span>
              <span className="tag-pill tabular">
                Max {limits.max_total_paise ? money(limits.max_total_paise) : rupees(profile.budget)}
              </span>
              {limits.max_eta_minutes && (
                <span className="tag-pill tabular">≤{limits.max_eta_minutes} min</span>
              )}
            </>
          )}
        </div>

        <div className="chat-subbar-actions">
          <button type="button" className="btn btn-ghost btn-sm" onClick={onBrowse}>
            <Store size={14} /> Browse menus
          </button>
          <button type="button" className="btn btn-outline btn-sm" onClick={onNewChat} disabled={busy}>
            <RotateCcw size={14} /> New chat
          </button>
        </div>
      </div>

      <div className="chat-scroll">
        {!turns.length && !busy ? (
          <div className="chat-empty">
            <h2>Order with Genie</h2>
            <p>
              Tell Genie your craving, spice level, or budget. It checks live menus, updates your cart, and asks for
              confirmation before placing any order.
            </p>
            <div className="prompt-chips">
              {starterPrompts.map((p) => (
                <button type="button" className="prompt-chip" key={p} onClick={() => onSend(p)}>
                  <span>{p}</span>
                  <ArrowRight size={15} />
                </button>
              ))}
            </div>
          </div>
        ) : (
          <div className="turns-list">
            {turns.map((turn, i) => (
              <div className="turn-block" key={`${turn.created_at || 'turn'}-${i}`}>
                <div className="msg-user">{turn.message}</div>
                <div className="msg-assistant">
                  <div className="msg-avatar" aria-hidden="true">
                    TG
                  </div>
                  <div className="msg-body">
                    <div className="msg-meta">
                      <strong>Genie</strong>
                      <span>MCP assistant</span>
                    </div>
                    <p className="reply-text">{turn.reply}</p>
                    <ToolTrace events={turn.events || []} />
                    {turn.restaurants && turn.restaurants.length > 0 && (
                      <ChatRestaurantCards
                        restaurants={turn.restaurants}
                        onSelect={(r) => onSend(`Show me the menu at ${r.name} (${r.id})`)}
                      />
                    )}
                    {turn.options && turn.options.length > 0 && (
                      <ChatDishCards
                        options={turn.options}
                        onSelect={(dish) =>
                          onSend(`Add one ${dish.name} (${dish.id}) to my cart and show checkout preview.`)
                        }
                      />
                    )}
                    {turn.preview && (
                      <PreviewCard
                        preview={turn.preview}
                        busy={busy || !pendingVisible || pendingPreview?.preview_id !== turn.preview.preview_id}
                        onApprove={(id) => onSend('yes', id)}
                        onReject={(id) => onSend('no', id)}
                      />
                    )}
                    {turn.error && (
                      <button
                        type="button"
                        className="btn btn-ghost btn-sm"
                        style={{ color: 'var(--orange-ink)', paddingLeft: 0, marginTop: 6 }}
                        disabled={busy}
                        onClick={() => onSend(turn.message)}
                      >
                        Try again <ArrowRight size={14} />
                      </button>
                    )}
                  </div>
                </div>
              </div>
            ))}

            {busy && (
              <div className="msg-assistant">
                <div className="msg-avatar" aria-hidden="true">
                  TG
                </div>
                <div className="msg-body">
                  <div className="msg-meta">
                    <strong>Genie</strong>
                    <span>Working…</span>
                  </div>
                  {streamText ? (
                    <p className="reply-text">{streamText}</p>
                  ) : (
                    <div className="typing" aria-label="Genie is thinking">
                      <i />
                      <i />
                      <i />
                    </div>
                  )}
                  <ToolTrace events={liveEvents} />
                </div>
              </div>
            )}
            <div ref={endRef} />
          </div>
        )}
      </div>

      <form
        className="composer"
        onSubmit={(e) => {
          e.preventDefault()
          onSend()
        }}
      >
        <div className="composer-box">
          <textarea
            aria-label="Message Genie"
            rows={2}
            placeholder="Ask Genie for dishes, swap items, adjust quantities, or request checkout…"
            value={input}
            onChange={(e) => onInputChange(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault()
                onSend()
              }
            }}
            disabled={busy}
          />
          <button
            type="submit"
            className="composer-send"
            aria-label="Send message"
            disabled={busy || !input.trim()}
          >
            <Send size={16} />
          </button>
        </div>
        <p className="composer-note">
          Genie checks your saved diet, allergies, and budget, and requires explicit preview approval before placing
          orders.
        </p>
      </form>
    </section>
  )
}
