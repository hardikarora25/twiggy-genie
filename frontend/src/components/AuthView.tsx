import { useState } from 'react'
import { ArrowRight, CheckCircle2 } from 'lucide-react'
import { friendlyError, request } from '../api'
import { deliveryCoordinates, emptyCoordinates } from '../delivery'
import { BrandLogo } from './Icons'
import { DeliveryLocation } from './DeliveryLocation'

type AuthMode = 'login' | 'signup'

const diets = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'nonveg', label: 'Non-vegetarian' },
]

const blankProfile = {
  email: '',
  password: '',
  city: 'Bengaluru',
  address: '',
  diet: 'veg',
  allergens: '',
  budget: '500',
  ...emptyCoordinates,
}

export function AuthView({ onAuth, sessionExpired = false }: {
  onAuth: (token: string) => void
  sessionExpired?: boolean
}) {
  const [mode, setMode] = useState<AuthMode>(sessionExpired ? 'login' : 'signup')
  const [fields, setFields] = useState(blankProfile)
  const [error, setError] = useState(sessionExpired ? 'Your session expired. Please sign in again.' : '')
  const [busy, setBusy] = useState(false)

  const update = (name: keyof typeof fields, value: string) => setFields((current) => ({
    ...current, [name]: value,
    ...((name === 'address' || name === 'city') && current[name] !== value ? emptyCoordinates : {}),
  }))

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setError('')
    setBusy(true)
    try {
      const body =
        mode === 'login'
          ? { email: fields.email, password: fields.password }
          : {
              email: fields.email,
              password: fields.password,
              city: fields.city,
              address: fields.address,
              diet: fields.diet,
              allergens: fields.allergens
                .split(',')
                .map((v) => v.trim())
                .filter(Boolean),
              budget: Number(fields.budget),
              ...deliveryCoordinates(fields),
            }
      const data = await request<{ token: string }>(`/api/auth/${mode}`, null, {
        method: 'POST',
        body: JSON.stringify(body),
      })
      onAuth(data.token)
    } catch (err) {
      setError(friendlyError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <main className="auth-shell">
      <section className="auth-intro">
        <BrandLogo />
        <div className="auth-intro-main">
          <span className="auth-kicker">6 cities · 120 kitchens · 3,000 dishes</span>
          <h1>Order food that fits your diet, budget, and timing.</h1>
          <p>
            Browse live local restaurants or ask Genie in plain English or Hinglish to build and review your cart.
          </p>
          <ul className="auth-points">
            <li>
              <CheckCircle2 size={17} />
              <span>Automatic dietary, allergen, and budget filtering across every menu</span>
            </li>
            <li>
              <CheckCircle2 size={17} />
              <span>Live bill breakdown, delivery ETA estimates, and order tracking</span>
            </li>
            <li>
              <CheckCircle2 size={17} />
              <span>Explicit checkout confirmation before any order is placed</span>
            </li>
          </ul>
        </div>
        <div className="auth-intro-foot">Twiggy Genie · Commerce &amp; MCP Ordering</div>
      </section>

      <section className="auth-panel">
        <div className="auth-card">
          <div className="auth-card-head">
            <h2>{mode === 'signup' ? 'Create account' : 'Sign in'}</h2>
            <p>
              {mode === 'signup'
                ? 'Set your delivery city, diet, and budget to start ordering.'
                : 'Sign in to access your saved cart, preferences, and orders.'}
            </p>
          </div>

          <div className="segmented" role="tablist" aria-label="Account mode">
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'signup'}
              className={mode === 'signup' ? 'active' : ''}
              onClick={() => {
                setMode('signup')
                setError('')
              }}
            >
              Sign up
            </button>
            <button
              type="button"
              role="tab"
              aria-selected={mode === 'login'}
              className={mode === 'login' ? 'active' : ''}
              onClick={() => {
                setMode('login')
                setError('')
              }}
            >
              Log in
            </button>
          </div>

          <form onSubmit={submit} className="form-stack">
            <label className="field">
              Email address
              <input
                required
                type="email"
                autoComplete="email"
                value={fields.email}
                onChange={(e) => update('email', e.target.value)}
                placeholder="you@example.com"
              />
            </label>

            <label className="field">
              Password
              <input
                required
                type="password"
                autoComplete={mode === 'signup' ? 'new-password' : 'current-password'}
                minLength={mode === 'signup' ? 8 : 1}
                value={fields.password}
                onChange={(e) => update('password', e.target.value)}
                placeholder="At least 8 characters"
              />
            </label>

            {mode === 'signup' && (
              <>
                <div className="form-grid">
                  <label className="field">
                    Delivery city
                    <input
                      required
                      value={fields.city}
                      onChange={(e) => update('city', e.target.value)}
                      placeholder="Bengaluru"
                    />
                  </label>
                  <label className="field">
                    Budget (₹)
                    <input
                      required
                      type="number"
                      min="0"
                      step="0.01"
                      value={fields.budget}
                      onChange={(e) => update('budget', e.target.value)}
                    />
                  </label>
                </div>

                <label className="field">
                  Delivery address
                  <input
                    required
                    value={fields.address}
                    onChange={(e) => update('address', e.target.value)}
                    placeholder="Street, area, landmark"
                  />
                </label>

                <DeliveryLocation
                  key={JSON.stringify([fields.address, fields.city])}
                  value={fields}
                  onChange={(coordinates) => setFields((current) => ({ ...current, ...coordinates }))}
                  disabled={busy}
                />

                <div className="form-grid">
                  <label className="field">
                    Food preference
                    <select value={fields.diet} onChange={(e) => update('diet', e.target.value)}>
                      {diets.map((d) => (
                        <option key={d.value} value={d.value}>
                          {d.label}
                        </option>
                      ))}
                    </select>
                  </label>

                  <label className="field">
                    <span>
                      Allergies <span className="hint">(comma separated)</span>
                    </span>
                    <input
                      value={fields.allergens}
                      onChange={(e) => update('allergens', e.target.value)}
                      placeholder="peanut, dairy"
                    />
                  </label>
                </div>
              </>
            )}

            {error && (
              <div role="alert" className="alert alert-error">
                <span>{error}</span>
              </div>
            )}

            <button type="submit" disabled={busy} className="btn btn-primary btn-wide">
              {busy ? 'Please wait…' : mode === 'signup' ? 'Create account' : 'Log in'}
              <ArrowRight size={16} />
            </button>
          </form>
        </div>
      </section>
    </main>
  )
}
