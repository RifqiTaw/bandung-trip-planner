import { skipToken, useQuery } from '@tanstack/react-query'
import { Car, Hourglass, Link2, Pencil, TriangleAlert } from 'lucide-react'
import { Fragment, useMemo, useState } from 'react'
import { Link, useNavigate, useSearchParams } from 'react-router'
import { planItinerary, type DayPlan, type Itinerary, type ItineraryRequest, type Place, type PlannedStop, type UnscheduledReason } from '../api'
import { PlacePhoto } from '../components/PlacePhoto'
import { RouteMap, type MapPoint } from '../components/RouteMap'
import { useDraft } from '../lib/draftContext'
import { formatDate, formatDuration, toMinutes } from '../lib/format'
import { drivingLegs } from '../lib/trip'
import { fromSearchParams, settingsFromRequest } from '../lib/tripRequest'

export function TripPage() {
  const [params] = useSearchParams()
  const search = params.toString()
  const request = useMemo(() => fromSearchParams(new URLSearchParams(search)), [search])
  const trip = useQuery({
    queryKey: ['itinerary', search],
    queryFn: request ? () => planItinerary(request) : skipToken,
    staleTime: Infinity,
    retry: false,
  })

  if (!request) {
    return (
      <Notice title="This trip link is incomplete">
        It needs a hotel and at least one attraction.{' '}
        <Link to="/plan" className="font-semibold text-emerald-800 underline">
          Plan a trip
        </Link>
      </Notice>
    )
  }
  if (trip.isPending) return <Planning />
  if (trip.error) {
    return (
      <Notice title="We could not plan that trip">
        <p>{trip.error.message}</p>
        <div className="mt-3 flex gap-4">
          <button type="button" onClick={() => trip.refetch()} className="font-semibold text-emerald-800 underline">
            Try again
          </button>
          <Link to="/plan" className="font-semibold text-emerald-800 underline">
            Change the plan
          </Link>
        </div>
      </Notice>
    )
  }
  return <TripView key={search} request={request} trip={trip.data} />
}

function Notice({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <div className="mx-auto max-w-2xl px-4 py-16 text-center">
      <h1 className="text-xl font-semibold">{title}</h1>
      <div className="mt-2 text-stone-600">{children}</div>
    </div>
  )
}

function Planning() {
  return (
    <div className="mx-auto max-w-6xl px-4 py-10" role="status" aria-live="polite">
      <p className="font-medium text-stone-700">Planning your trip…</p>
      <div className="mt-4 grid gap-4 lg:grid-cols-2" aria-hidden="true">
        <div className="space-y-3">
          {[0, 1, 2, 3].map((i) => (
            <div key={i} className="h-24 animate-pulse rounded-2xl bg-stone-200" />
          ))}
        </div>
        <div className="h-96 animate-pulse rounded-2xl bg-stone-200" />
      </div>
    </div>
  )
}

function TripView({ request, trip }: { request: ItineraryRequest; trip: Itinerary }) {
  const navigate = useNavigate()
  const { replace } = useDraft()
  const [dayIndex, setDayIndex] = useState(0)
  const [copied, setCopied] = useState(false)
  const day = trip.days[dayIndex]

  const markers = useMemo<MapPoint[]>(() => {
    if (!day) return []
    return [
      { id: 'hotel', lat: trip.hotel.latitude, lng: trip.hotel.longitude, label: 'H', name: trip.hotel.name, kind: 'hotel' },
      ...day.stops.map((stop, i): MapPoint => ({
        id: String(stop.place.id),
        lat: stop.place.latitude,
        lng: stop.place.longitude,
        label: String(i + 1),
        name: stop.place.name,
        kind: 'stop',
      })),
    ]
  }, [day, trip.hotel])
  const path = useMemo<[number, number][]>(
    () => (markers.length > 0 ? [...markers, markers[0]].map((m) => [m.lat, m.lng]) : []),
    [markers],
  )

  function adjust() {
    replace({ hotelId: request.hotel_id, placeIds: request.place_ids, settings: settingsFromRequest(request) })
    navigate('/plan')
  }

  async function copyLink() {
    try {
      await navigator.clipboard.writeText(window.location.href)
      setCopied(true)
      setTimeout(() => setCopied(false), 2000)
    } catch {
      // clipboard unavailable (insecure context): the address bar still has the link
    }
  }

  const lastDate = trip.days.at(-1)?.date ?? trip.start_date

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-start sm:justify-between">
        <div>
          <h1 className="text-3xl font-bold tracking-tight">Your trip</h1>
          <p className="mt-1 text-stone-600">
            From <span className="font-medium">{trip.hotel.name}</span> · {formatDate(trip.start_date)}
            {lastDate !== trip.start_date && ` – ${formatDate(lastDate)}`}
          </p>
        </div>
        <div className="flex gap-2">
          <button
            type="button"
            onClick={adjust}
            className="inline-flex items-center gap-2 rounded-xl border border-stone-300 bg-white px-4 py-2 text-sm font-semibold hover:border-emerald-600"
          >
            <Pencil className="size-4" aria-hidden="true" /> Adjust
          </button>
          <button
            type="button"
            onClick={copyLink}
            className="inline-flex items-center gap-2 rounded-xl border border-stone-300 bg-white px-4 py-2 text-sm font-semibold hover:border-emerald-600"
          >
            <Link2 className="size-4" aria-hidden="true" /> {copied ? 'Link copied' : 'Copy link'}
          </button>
        </div>
      </div>

      <dl className="mt-6 grid grid-cols-2 gap-3 sm:grid-cols-4">
        <Stat label="Attractions" value={`${trip.visited_count} of ${trip.visited_count + trip.unscheduled.length}`} />
        <Stat label="Days used" value={`${trip.days.length} of ${request.days}`} />
        <Stat label="Driving" value={formatDuration(trip.travel_minutes)} />
        <Stat label="Match with your priorities" value={`${Math.round(trip.score * 100)}%`} />
      </dl>

      {day ? (
        <>
          <div className="mt-8 flex flex-wrap gap-2" role="group" aria-label="Choose a day">
            {trip.days.map((plan, index) => (
              <button
                key={plan.day}
                type="button"
                aria-pressed={index === dayIndex}
                onClick={() => setDayIndex(index)}
                className={`rounded-xl border px-4 py-2 text-left text-sm transition-colors ${
                  index === dayIndex
                    ? 'border-emerald-700 bg-emerald-700 text-white'
                    : 'border-stone-300 bg-white hover:border-emerald-600'
                }`}
              >
                <span className="block font-semibold">Day {plan.day}</span>
                <span className={index === dayIndex ? 'text-emerald-100' : 'text-stone-500'}>
                  {formatDate(plan.date)} · {plan.stops.length} {plan.stops.length === 1 ? 'stop' : 'stops'}
                </span>
              </button>
            ))}
          </div>

          <div className="mt-6 grid gap-6 lg:grid-cols-[minmax(0,1fr)_minmax(0,1fr)]">
            <DayTimeline day={day} hotel={trip.hotel} />
            {/* on narrow screens the map comes first, so the route is visible before the details */}
            <div className="order-first lg:sticky lg:top-20 lg:order-none lg:self-start">
              <RouteMap markers={markers} path={path} className="h-64 lg:h-[34rem]" />
              <p className="mt-2 text-xs text-stone-500">Dashed line connects the stops in order; it is not the driving route.</p>
            </div>
          </div>
        </>
      ) : (
        <p className="mt-8 rounded-2xl border border-amber-200 bg-amber-50 p-5 text-amber-900">
          None of the selected attractions could be scheduled. See the reasons below, then adjust the plan.
        </p>
      )}

      {trip.unscheduled.length > 0 && (
        <section className="mt-10" aria-labelledby="left-out">
          <h2 id="left-out" className="flex items-center gap-2 text-lg font-semibold">
            <TriangleAlert className="size-5 text-amber-600" aria-hidden="true" />
            Left out ({trip.unscheduled.length})
          </h2>
          <ul className="mt-3 grid gap-3 sm:grid-cols-2">
            {trip.unscheduled.map(({ place, reason }) => (
              <li key={place.id} className="rounded-2xl border border-amber-200 bg-amber-50 p-4">
                <Link to={`/places/${place.slug}`} className="font-semibold hover:underline">
                  {place.name}
                </Link>
                <p className="mt-1 text-sm text-amber-900">{REASONS[reason]}</p>
              </li>
            ))}
          </ul>
        </section>
      )}
    </div>
  )
}

const REASONS: Record<UnscheduledReason, string> = {
  unavailable:
    'Closed on your travel dates, or its opening window is too short for a visit. Try other dates.',
  no_room: "Doesn't fit in the days you have. Add a day, start earlier or finish later, or drop another attraction.",
}

function Stat({ label, value }: { label: string; value: string }) {
  return (
    <div className="rounded-2xl border border-stone-200 bg-white p-4">
      <dt className="text-xs text-stone-500">{label}</dt>
      <dd className="mt-1 text-xl font-semibold">{value}</dd>
    </div>
  )
}

function DayTimeline({ day, hotel }: { day: DayPlan; hotel: Place }) {
  const legs = drivingLegs(day)
  return (
    <ol className="flex flex-col gap-2">
      <Endpoint time={day.hotel_departure} text={`Leave ${hotel.name}`} />
      {day.stops.map((stop, index) => (
        <Fragment key={stop.place.id}>
          <Leg minutes={legs[index]} />
          <StopCard number={index + 1} stop={stop} />
        </Fragment>
      ))}
      <Leg minutes={legs[day.stops.length]} />
      <Endpoint time={day.hotel_return} text={`Back at ${hotel.name}`} />
    </ol>
  )
}

function Endpoint({ time, text }: { time: string; text: string }) {
  return (
    <li className="flex items-center gap-3 rounded-2xl bg-stone-800 px-4 py-3 text-white">
      <span className="font-semibold tabular-nums">{time}</span>
      <span className="text-sm text-stone-200">{text}</span>
    </li>
  )
}

function Leg({ minutes }: { minutes: number }) {
  return (
    <li className="flex items-center gap-2 pl-6 text-sm text-stone-500" aria-label={`Drive ${formatDuration(minutes)}`}>
      <Car className="size-4" aria-hidden="true" />
      {formatDuration(minutes)} drive
    </li>
  )
}

function StopCard({ number, stop }: { number: number; stop: PlannedStop }) {
  const { place } = stop
  const visitMinutes = toMinutes(stop.departure) - toMinutes(stop.start)
  return (
    <li className="flex gap-4 rounded-2xl border border-stone-200 bg-white p-3 shadow-sm">
      <div className="relative shrink-0">
        <PlacePhoto place={place} showCredit={false} className="size-20 rounded-xl" />
        <span className="absolute -top-2 -left-2 grid size-7 place-items-center rounded-full border-2 border-white bg-emerald-600 text-sm font-bold text-white">
          {number}
        </span>
      </div>
      <div className="min-w-0 flex-1">
        <h3 className="font-semibold">
          <Link to={`/places/${place.slug}`} className="hover:text-emerald-800 hover:underline">
            {place.name}
          </Link>
        </h3>
        <p className="text-sm text-stone-700 tabular-nums">
          {stop.start} – {stop.departure} · {formatDuration(visitMinutes)}
        </p>
        {stop.wait_minutes > 0 && (
          <p className="mt-1 flex items-center gap-1.5 text-sm text-amber-800">
            <Hourglass className="size-4" aria-hidden="true" />
            Arrive {stop.arrival}, opens {stop.start} · wait {formatDuration(stop.wait_minutes)}
          </p>
        )}
        <p className="mt-1 text-xs text-stone-500">{Math.round(stop.match * 100)}% match</p>
      </div>
    </li>
  )
}
