import { useEffect, useRef, useState } from 'react'
import { emptyCoordinates, type CoordinateDraft } from '../delivery'

export function DeliveryLocation({ value, onChange, disabled }: {
  value: CoordinateDraft
  onChange: (coordinates: CoordinateDraft) => void
  disabled: boolean
}) {
  const [locating, setLocating] = useState(false)
  const [message, setMessage] = useState('')
  const request = useRef(0)
  useEffect(() => () => { request.current += 1 }, [])

  const setCoordinates = (coordinates: CoordinateDraft) => {
    request.current += 1
    setLocating(false)
    setMessage('')
    onChange(coordinates)
  }

  const locate = () => {
    if (!navigator.geolocation) {
      setMessage('Device location is unavailable. Paste coordinates from your map, or use a city estimate.')
      return
    }
    const id = ++request.current
    setLocating(true)
    setMessage('')
    navigator.geolocation.getCurrentPosition(({ coords }) => {
      if (request.current !== id) return
      setCoordinates({ delivery_lat: String(coords.latitude), delivery_lng: String(coords.longitude) })
      setMessage('Device location added. Check that it matches your delivery address before saving.')
    }, () => {
      if (request.current !== id) return
      setLocating(false)
      setMessage('Could not get device location. Paste coordinates from your map, or use a city estimate.')
    }, { enableHighAccuracy: true, timeout: 10000, maximumAge: 0 })
  }

  return (
    <fieldset className="form-stack" disabled={disabled}>
      <legend>Delivery location <span className="hint">(optional)</span></legend>
      <p className="hint">
        If you are at the delivery address, use your current location. You can also paste latitude and longitude
        from a map pin. Leave both blank for a city estimate.
      </p>
      <div className="allergen-presets">
        <button type="button" className="btn btn-outline btn-sm" onClick={locate} disabled={locating}>
          {locating ? 'Finding location…' : 'Use current location'}
        </button>
        {(value.delivery_lat || value.delivery_lng || locating) && (
          <button type="button" className="btn btn-ghost btn-sm" onClick={() => setCoordinates(emptyCoordinates)}>
            Use city estimate
          </button>
        )}
      </div>
      {message && <p className="hint" role="status">{message}</p>}
      <div className="form-grid">
        <label className="field">
          Latitude
          <input type="number" step="any" min={-90} max={90} value={value.delivery_lat}
            onChange={(e) => setCoordinates({ delivery_lat: e.target.value, delivery_lng: value.delivery_lng })} />
        </label>
        <label className="field">
          Longitude
          <input type="number" step="any" min={-180} max={180} value={value.delivery_lng}
            onChange={(e) => setCoordinates({ delivery_lat: value.delivery_lat, delivery_lng: e.target.value })} />
        </label>
      </div>
    </fieldset>
  )
}
