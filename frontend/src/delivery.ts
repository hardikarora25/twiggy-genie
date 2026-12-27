export type CoordinateDraft = { delivery_lat: string; delivery_lng: string }

export const emptyCoordinates: CoordinateDraft = { delivery_lat: '', delivery_lng: '' }

export function deliveryCoordinates(draft: CoordinateDraft) {
  const lat = draft.delivery_lat.trim()
  const lng = draft.delivery_lng.trim()
  if (!lat && !lng) return { delivery_lat: null, delivery_lng: null }
  if (!lat || !lng) throw new Error('Enter both coordinates, or clear both to use a city estimate.')
  const latitude = Number(lat)
  const longitude = Number(lng)
  if (!Number.isFinite(latitude) || !Number.isFinite(longitude) ||
      Math.abs(latitude) > 90 || Math.abs(longitude) > 180) {
    throw new Error('Enter a latitude from −90 to 90 and a longitude from −180 to 180.')
  }
  return { delivery_lat: latitude, delivery_lng: longitude }
}

export function estimateLabel(minutes: number, origin?: string | null): string {
  if (origin === 'city_average') return `Est. ${minutes} min · city estimate`
  if (origin === 'address_coordinates') return `Est. ${minutes} min · address estimate`
  return `Est. ${minutes} min`
}
