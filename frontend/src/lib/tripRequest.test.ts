import { describe, expect, it } from 'vitest'
import type { ItineraryRequest } from '../api'
import { buildRequest, defaultSettings, fromSearchParams, settingsFromRequest, toSearchParams } from './tripRequest'

const request: ItineraryRequest = {
  hotel_id: 50,
  place_ids: [17, 18, 5],
  days: 4,
  start_date: '2026-11-07',
  day_start: '09:30',
  day_end: '18:00',
  weights: { time: 0.2, rating: 1, price: 0 },
}

const parse = (query: string) => fromSearchParams(new URLSearchParams(query))

describe('trip links', () => {
  it('round-trips a request through the URL', () => {
    expect(fromSearchParams(toSearchParams(request))).toEqual(request)
  })

  it('keeps the order of the attractions', () => {
    expect(fromSearchParams(toSearchParams(request))?.place_ids).toEqual([17, 18, 5])
  })

  it.each([
    ['no hotel', 'places=1,2'],
    ['no attractions', 'hotel=50'],
    ['empty attractions', 'hotel=50&places='],
    ['a non-numeric attraction', 'hotel=50&places=1,abc'],
    ['a non-numeric hotel', 'hotel=x&places=1'],
    ['too many attractions', `hotel=50&places=${Array.from({ length: 31 }, (_, i) => i + 1).join(',')}`],
  ])('rejects a link with %s', (_, query) => {
    expect(parse(query)).toBeNull()
  })

  it('drops duplicate attractions', () => {
    expect(parse('hotel=50&places=1,2,1')?.place_ids).toEqual([1, 2])
  })

  it('clamps days and weights and falls back to defaults for junk', () => {
    const parsed = parse('hotel=50&places=1&days=99&wt=5&wr=-1&wp=abc&from=25:00&to=nope&date=tomorrow')!
    const defaults = defaultSettings()

    expect(parsed.days).toBe(7)
    expect(parsed.weights).toEqual({ time: 1, rating: 0, price: 1 })
    expect([parsed.day_start, parsed.day_end]).toEqual([defaults.dayStart, defaults.dayEnd])
    expect(parsed.start_date).toBe(defaults.startDate)
  })

  it('uses the defaults for everything optional', () => {
    const parsed = parse('hotel=50&places=1')!
    const defaults = defaultSettings()

    expect(settingsFromRequest(parsed)).toEqual(defaults)
  })
})

describe('buildRequest', () => {
  it('maps the form settings onto the API fields', () => {
    const settings = {
      days: 4,
      startDate: '2026-11-07',
      dayStart: '09:30',
      dayEnd: '18:00',
      weights: { time: 0.2, rating: 1, price: 0 },
    }

    expect(buildRequest(50, [17, 18, 5], settings)).toEqual(request)
  })
})
