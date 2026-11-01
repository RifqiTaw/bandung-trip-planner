import type { DayPlan } from '../api'
import { toMinutes } from './format'

/**
 * Driving minutes before each stop, plus one final entry for the way back to the hotel.
 * The API gives clock times, so a leg is the gap between leaving one place and arriving at the next.
 */
export function drivingLegs(day: DayPlan): number[] {
  const legs: number[] = []
  let previous = day.hotel_departure
  for (const stop of day.stops) {
    legs.push(toMinutes(stop.arrival) - toMinutes(previous))
    previous = stop.departure
  }
  legs.push(toMinutes(day.hotel_return) - toMinutes(previous))
  return legs
}
