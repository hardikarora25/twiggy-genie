export type Diet = 'veg' | 'jain' | 'eggetarian' | 'nonveg'

export type Profile = {
  user_id: string
  city: string
  address: string | null
  diet: string
  allergens: string[]
  budget: number
  delivery_lat: number | null
  delivery_lng: number | null
}

export type CartLine = {
  dish_id: string
  name: string
  quantity: number
  unit_price_paise: number
  line_total_paise: number
}

export type CartTotals = {
  subtotal_paise: number
  tax_paise: number
  delivery_fee_paise: number
  discount_paise: number
  total_paise: number
}

export type Cart = {
  revision: number
  restaurant_id: string | null
  lines: CartLine[]
  totals: CartTotals
  eta_minutes: number | null
  eta_origin?: string | null
}

export type Restaurant = {
  id: string
  name: string
  city: string
  cuisine: string
  rating: number
  open_hours?: string
  dataset_is_open?: boolean
  is_open: boolean
  price_band?: number
  min_price: number
  eta_minutes: number
  eta_origin?: string
}

export type RestaurantDetail = {
  id: string
  name: string
  city: string
  cuisine: string
  rating: number
  open_hours: string
  dataset_is_open: boolean
  is_open: boolean
  price_band: number
  description: string
  lat: number
  lng: number
}

export type Dish = {
  id: string
  name: string
  restaurant_id: string
  price: number
  veg_type: string
  jain_friendly?: boolean
  spice_level: number
  allergens?: string[]
  prep_minutes?: number
  eta_minutes: number
  eta_origin?: string
  rating: number
  cuisine?: string
  is_available: boolean
}

export type MenuView = {
  restaurant: RestaurantDetail
  dishes: Dish[]
}

export type Preview = {
  preview_id: string
  stage: number
  expires_at: string
  requires_second_approval: boolean
  summary: {
    restaurant_name: string
    address: string | null
    lines: CartLine[]
    totals: CartTotals
    eta_minutes: number
    eta_origin?: string
  }
}

export type Order = {
  id: string
  status: string
  total_paise: number
  restaurant_id: string
  created_at: string
  summary?: Preview['summary']
}

export type ToolEvent = {
  tool: string
  index: number
  status?: string
  code?: string
}

export type ChatLimits = {
  diet?: string
  exclude_allergens?: string[]
  max_total_paise?: number
  max_eta_minutes?: number
}

export type Turn = {
  message: string
  reply: string
  created_at?: string
  events: ToolEvent[]
  limits?: ChatLimits
  options?: Dish[]
  restaurants?: Restaurant[]
  preview?: Preview
  order_id?: string
  error?: { code: string; message: string }
}

export type ChatHistory = {
  turns: Turn[]
  limits: ChatLimits
  pending_preview_id: string | null
}

export type ChatResult = {
  reply: string
  events: ToolEvent[]
  cart: Cart | null
  limits?: ChatLimits
  options?: Dish[]
  restaurants?: Restaurant[]
  preview?: Preview
  order?: Order
  error?: { code: string; message: string }
}

export type CatalogueQuery = {
  q?: string
  dish_q?: string
  cuisine?: string
  max_price?: number
  max_eta_minutes?: number
  min_rating?: number
  diet?: string
  available_only?: boolean
  limit?: number
}
