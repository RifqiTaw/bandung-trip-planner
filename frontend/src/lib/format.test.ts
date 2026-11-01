import { describe, expect, it } from 'vitest'
import { formatDate, formatDuration, formatPrice, shortClock, toIsoDate, toMinutes } from './format'

describe('formatDuration', () => {
  it.each([
    [0, '0 min'],
    [45, '45 min'],
    [60, '1 h'],
    [95, '1 h 35 min'],
    [600, '10 h'],
  ])('%i minutes -> %s', (minutes, expected) => {
    expect(formatDuration(minutes)).toBe(expected)
  })
})

describe('clock helpers', () => {
  it('converts HH:MM to minutes', () => {
    expect(toMinutes('00:00')).toBe(0)
    expect(toMinutes('08:26')).toBe(506)
    expect(toMinutes('20:00')).toBe(1200)
  })

  it('trims seconds from API times', () => {
    expect(shortClock('09:00:00')).toBe('09:00')
    expect(shortClock('09:00')).toBe('09:00')
  })
})

describe('dates', () => {
  it('formats a local date without shifting it through UTC', () => {
    expect(toIsoDate(new Date(2026, 10, 2, 0, 30))).toBe('2026-11-02')
    expect(toIsoDate(new Date(2026, 10, 2, 23, 59))).toBe('2026-11-02')
  })

  it('formats a day for display', () => {
    expect(formatDate('2026-11-02')).toBe('Mon 2 Nov')
  })
})

describe('formatPrice', () => {
  it('says Free for zero', () => {
    expect(formatPrice(0)).toBe('Free')
  })

  it('formats rupiah', () => {
    expect(formatPrice(20000)).toMatch(/^Rp\s?20\.000$/)
  })
})
