import { describe, expect, it } from 'vitest'
import type { DayPlan, PlannedStop } from '../api'
import { drivingLegs } from './trip'

const stop = (arrival: string, departure: string): PlannedStop => ({
  place: {} as PlannedStop['place'],
  arrival,
  start: arrival,
  departure,
  wait_minutes: 0,
  match: 0.5,
})

const day = (stops: PlannedStop[], hotel_departure = '08:00', hotel_return = '17:00'): DayPlan => ({
  day: 1,
  date: '2026-11-02',
  weekday: 'Monday',
  hotel_departure,
  hotel_return,
  travel_minutes: 0,
  stops,
})

describe('drivingLegs', () => {
  it('measures the gap before each stop and the way back', () => {
    const legs = drivingLegs(day([stop('08:30', '10:00'), stop('10:20', '12:00')], '08:00', '12:45'))

    expect(legs).toEqual([30, 20, 45])
  })

  it('is just the way back when there are no stops', () => {
    expect(drivingLegs(day([], '08:00', '08:00'))).toEqual([0])
  })

  it('does not count waiting for a place to open as driving', () => {
    const waiting = { ...stop('09:00', '11:00'), start: '10:00' } // arrived 09:00, visit starts 10:00
    const legs = drivingLegs(day([stop('08:30', '09:00'), waiting], '08:00', '11:30'))

    expect(legs).toEqual([30, 0, 30])
  })
})
