import type { ItineraryRequest, Weights } from '../api'
import { tomorrowIso } from './format'

/** Everything the planner form asks besides the hotel and the attractions. */
export type Settings = {
  days: number
  startDate: string
  dayStart: string
  dayEnd: string
  weights: Weights
}

export const MAX_DAYS = 7
export const MAX_PLACES = 30

export const defaultSettings = (): Settings => ({
  days: 3,
  startDate: tomorrowIso(),
  dayStart: '08:00',
  dayEnd: '20:00',
  weights: { time: 1, rating: 1, price: 1 },
})

export const buildRequest = (hotelId: number, placeIds: number[], settings: Settings): ItineraryRequest => ({
  hotel_id: hotelId,
  place_ids: placeIds,
  days: settings.days,
  start_date: settings.startDate,
  day_start: settings.dayStart,
  day_end: settings.dayEnd,
  weights: settings.weights,
})

export const settingsFromRequest = (request: ItineraryRequest): Settings => ({
  days: request.days,
  startDate: request.start_date,
  dayStart: request.day_start,
  dayEnd: request.day_end,
  weights: request.weights,
})

// A trip lives in the URL so it can be shared and survives a reload:
// /trip?hotel=50&places=17,18&days=3&date=2026-11-02&from=08:00&to=20:00&wt=1&wr=1&wp=0.5

export function toSearchParams(request: ItineraryRequest): URLSearchParams {
  return new URLSearchParams({
    hotel: String(request.hotel_id),
    places: request.place_ids.join(','),
    days: String(request.days),
    date: request.start_date,
    from: request.day_start,
    to: request.day_end,
    wt: String(request.weights.time),
    wr: String(request.weights.rating),
    wp: String(request.weights.price),
  })
}

const integer = (value: string | null) => (value !== null && /^\d+$/.test(value) ? Number(value) : null)
const clock = (value: string | null, fallback: string) =>
  value !== null && /^([01]\d|2[0-3]):[0-5]\d$/.test(value) ? value : fallback
const weight = (value: string | null) => {
  const number = value === null ? 1 : Number(value)
  return Number.isFinite(number) ? Math.min(1, Math.max(0, number)) : 1
}
const isoDate = (value: string | null, fallback: string) =>
  value !== null && /^\d{4}-\d{2}-\d{2}$/.test(value) && !Number.isNaN(Date.parse(value)) ? value : fallback

/** Returns null when the link does not name a hotel and at least one attraction. */
export function fromSearchParams(params: URLSearchParams): ItineraryRequest | null {
  const hotel = integer(params.get('hotel'))
  const places = (params.get('places') ?? '').split(',').map(integer)
  if (hotel === null || places.length === 0 || places.length > MAX_PLACES || places.some((id) => id === null)) {
    return null
  }
  const placeIds = [...new Set(places as number[])]
  const defaults = defaultSettings()
  return {
    hotel_id: hotel,
    place_ids: placeIds,
    days: Math.min(MAX_DAYS, Math.max(1, integer(params.get('days')) ?? defaults.days)),
    start_date: isoDate(params.get('date'), defaults.startDate),
    day_start: clock(params.get('from'), defaults.dayStart),
    day_end: clock(params.get('to'), defaults.dayEnd),
    weights: { time: weight(params.get('wt')), rating: weight(params.get('wr')), price: weight(params.get('wp')) },
  }
}
