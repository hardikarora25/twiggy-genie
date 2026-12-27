import { expect, it } from 'vitest'
import { deliveryCoordinates, emptyCoordinates, estimateLabel } from './delivery'

it('keeps the city fallback and accepts valid coordinates including zero', () => {
  expect(deliveryCoordinates(emptyCoordinates)).toEqual({ delivery_lat: null, delivery_lng: null })
  expect(deliveryCoordinates({ delivery_lat: '0', delivery_lng: '77.04' })).toEqual({
    delivery_lat: 0,
    delivery_lng: 77.04,
  })
})

it('rejects a partial pair and invalid coordinate bounds', () => {
  expect(() => deliveryCoordinates({ delivery_lat: '12', delivery_lng: '' })).toThrow('Enter both coordinates')
  expect(() => deliveryCoordinates({ delivery_lat: '-91', delivery_lng: '77' })).toThrow('latitude')
  expect(() => deliveryCoordinates({ delivery_lat: '12', delivery_lng: 'Infinity' })).toThrow('longitude')
})

it('distinguishes city and address estimates', () => {
  expect(estimateLabel(18, 'city_average')).toBe('Est. 18 min · city estimate')
  expect(estimateLabel(18, 'address_coordinates')).toBe('Est. 18 min · address estimate')
  expect(estimateLabel(18)).toBe('Est. 18 min')
})
