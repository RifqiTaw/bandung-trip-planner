export type Category = {
  id: number
  slug: string
  name: string
}

export type Place = {
  id: number
  kind: 'attraction' | 'hotel'
  name: string
  slug: string
  address: string | null
  latitude: number
  longitude: number
  rating: number | null
  ticket_price: number
  visit_minutes: number | null
  photo_url: string | null
  photo_credit: string | null
  categories: Category[]
}

export type OpeningHours = {
  weekday: number // 0 = Monday
  opens_at: string // "HH:MM:SS"
  closes_at: string
}

export type PlaceDetail = Place & {
  description: string | null
  photo_license: string | null
  photo_source_url: string | null
  opening_hours: OpeningHours[]
}

export type Weights = {
  time: number
  rating: number
  price: number
}

export type ItineraryRequest = {
  hotel_id: number
  place_ids: number[]
  days: number
  start_date: string // YYYY-MM-DD
  day_start: string // HH:MM
  day_end: string // HH:MM
  weights: Weights
}

export type PlannedStop = {
  place: Place
  arrival: string // HH:MM
  start: string
  departure: string
  wait_minutes: number
  match: number // 0-1
}

export type DayPlan = {
  day: number // 1-based
  date: string
  weekday: string
  hotel_departure: string
  hotel_return: string
  travel_minutes: number
  stops: PlannedStop[]
}

export type UnscheduledReason = 'unavailable' | 'no_room'

export type Unscheduled = {
  place: Place
  reason: UnscheduledReason
}

export type Itinerary = {
  hotel: Place
  start_date: string
  days: DayPlan[]
  unscheduled: Unscheduled[]
  visited_count: number
  travel_minutes: number
  score: number
}

export class ApiError extends Error {
  status: number

  constructor(message: string, status: number) {
    super(message)
    this.status = status
  }
}

async function describeError(response: Response): Promise<string> {
  try {
    const { detail } = await response.json()
    if (typeof detail === 'string') return detail
    if (Array.isArray(detail)) return detail.map((issue: { msg: string }) => issue.msg).join('; ')
  } catch {
    // body was not JSON; fall through to the status line
  }
  return `${response.status} ${response.statusText}`
}

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  const response = await fetch(path, init)
  if (!response.ok) throw new ApiError(await describeError(response), response.status)
  return response.json() as Promise<T>
}

export const fetchPlaces = (kind?: Place['kind']) =>
  request<Place[]>(kind ? `/api/places?kind=${kind}` : '/api/places')

export const fetchCategories = () => request<Category[]>('/api/categories')

export const fetchPlace = (slug: string) => request<PlaceDetail>(`/api/places/${encodeURIComponent(slug)}`)

export const planItinerary = (body: ItineraryRequest) =>
  request<Itinerary>('/api/itineraries', {
    method: 'POST',
    headers: { 'Content-Type': 'application/json' },
    body: JSON.stringify(body),
  })
