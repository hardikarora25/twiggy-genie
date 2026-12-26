import { useState } from 'react'
import { ArrowRight } from 'lucide-react'
import { friendlyError } from '../api'
import type { Profile } from '../types'

const diets = [
  { value: 'veg', label: 'Vegetarian' },
  { value: 'jain', label: 'Jain' },
  { value: 'eggetarian', label: 'Eggetarian' },
  { value: 'nonveg', label: 'Non-vegetarian' },
]

const commonAllergens = ['peanut', 'dairy', 'gluten', 'egg', 'soy', 'tree_nut']

export function ProfileView({
  profile,
  onSave,
  onError,
}: {
  profile: Profile
  onSave: (p: Profile) => Promise<void>
  onError: (msg: string) => void
}) {
  const [form, setForm] = useState({
    ...profile,
    budget: String(profile.budget),
    allergens: profile.allergens.join(', '),
    delivery_lat: profile.delivery_lat?.toString() || '',
    delivery_lng: profile.delivery_lng?.toString() || '',
  })
  const [busy, setBusy] = useState(false)

  const parsedAllergens = form.allergens
    .split(',')
    .map((s) => s.trim().toLowerCase())
    .filter(Boolean)

  const toggleAllergen = (item: string) => {
    const exists = parsedAllergens.includes(item)
    const next = exists ? parsedAllergens.filter((a) => a !== item) : [...parsedAllergens, item]
    setForm({ ...form, allergens: next.join(', ') })
  }

  const submit = async (e: React.FormEvent) => {
    e.preventDefault()
    setBusy(true)
    try {
      await onSave({
        ...profile,
        city: form.city,
        address: form.address,
        diet: form.diet,
        budget: Number(form.budget),
        allergens: form.allergens
          .split(',')
          .map((s) => s.trim())
          .filter(Boolean),
        delivery_lat: form.delivery_lat ? Number(form.delivery_lat) : null,
        delivery_lng: form.delivery_lng ? Number(form.delivery_lng) : null,
      })
    } catch (err) {
      onError(friendlyError(err))
    } finally {
      setBusy(false)
    }
  }

  return (
    <section className="page-wrap">
      <div className="page-head">
        <h1>Delivery &amp; dietary preferences</h1>
        <p>Every restaurant search, cart edit, and Genie suggestion follows these saved rules.</p>
      </div>

      <form onSubmit={submit} className="profile-card form-stack">
        <div className="form-grid">
          <label className="field">
            Delivery city
            <input required value={form.city} onChange={(e) => setForm({ ...form, city: e.target.value })} />
          </label>
          <label className="field">
            Budget (₹)
            <input
              required
              type="number"
              min="0"
              step="0.01"
              value={form.budget}
              onChange={(e) => setForm({ ...form, budget: e.target.value })}
            />
          </label>
        </div>

        <label className="field">
          Address
          <input
            required
            value={form.address || ''}
            onChange={(e) => setForm({ ...form, address: e.target.value })}
            placeholder="Street, area, landmark"
          />
        </label>

        <label className="field">
          Diet
          <select value={form.diet} onChange={(e) => setForm({ ...form, diet: e.target.value })}>
            {diets.map((d) => (
              <option key={d.value} value={d.value}>
                {d.label}
              </option>
            ))}
          </select>
        </label>

        <div className="field">
          <label htmlFor="allergens-input">Allergies</label>
          <input
            id="allergens-input"
            value={form.allergens}
            onChange={(e) => setForm({ ...form, allergens: e.target.value })}
            placeholder="peanut, dairy"
          />
          <div className="allergen-presets">
            {commonAllergens.map((item) => (
              <button
                type="button"
                key={item}
                className={`chip ${parsedAllergens.includes(item) ? 'active' : ''}`}
                onClick={() => toggleAllergen(item)}
              >
                {item}
              </button>
            ))}
          </div>
        </div>

        <div className="form-grid">
          <label className="field">
            <span>
              Latitude <span className="hint">(optional)</span>
            </span>
            <input
              type="number"
              step="any"
              value={form.delivery_lat}
              onChange={(e) => setForm({ ...form, delivery_lat: e.target.value })}
            />
          </label>
          <label className="field">
            <span>
              Longitude <span className="hint">(optional)</span>
            </span>
            <input
              type="number"
              step="any"
              value={form.delivery_lng}
              onChange={(e) => setForm({ ...form, delivery_lng: e.target.value })}
            />
          </label>
        </div>

        <p style={{ fontSize: '0.78rem', color: 'var(--muted)', margin: 0 }}>
          Supply both latitude and longitude for distance-based delivery ETA; otherwise the city average is used.
        </p>

        <div>
          <button type="submit" disabled={busy} className="btn btn-primary">
            {busy ? 'Saving…' : 'Save preferences'}
            <ArrowRight size={16} />
          </button>
        </div>
      </form>
    </section>
  )
}
