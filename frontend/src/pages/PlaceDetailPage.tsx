import { ArrowLeft, MapPin } from 'lucide-react'
import { useMemo } from 'react'
import { Link, useParams } from 'react-router'
import { ApiError } from '../api'
import { AddToTripButton, CategoryPills, PlaceMeta } from '../components/PlaceCard'
import { PlacePhoto } from '../components/PlacePhoto'
import { RouteMap, type MapPoint } from '../components/RouteMap'
import { useDraft } from '../lib/draftContext'
import { WEEKDAYS, shortClock } from '../lib/format'
import { usePlace } from '../queries'

export function PlaceDetailPage() {
  const { slug = '' } = useParams()
  const { data: place, isPending, error } = usePlace(slug)
  const { draft, toggleAttraction, setHotel } = useDraft()

  const markers = useMemo<MapPoint[]>(
    () =>
      place
        ? [{ id: String(place.id), lat: place.latitude, lng: place.longitude, label: '•', name: place.name, kind: 'stop' }]
        : [],
    [place],
  )

  if (isPending) return <p className="mx-auto max-w-6xl px-4 py-10 text-stone-500">Loading…</p>
  if (error) {
    return (
      <div className="mx-auto max-w-6xl px-4 py-10">
        <p className="text-red-700">
          {error instanceof ApiError && error.status === 404 ? 'We could not find that place.' : error.message}
        </p>
        <Link to="/" className="mt-3 inline-block font-semibold text-emerald-800 underline">
          Back to all attractions
        </Link>
      </div>
    )
  }

  const isHotel = place.kind === 'hotel'
  const hours = new Map(place.opening_hours.map((h) => [h.weekday, h]))

  return (
    <div className="mx-auto max-w-6xl px-4 py-8">
      <Link to="/" className="inline-flex items-center gap-1.5 text-sm font-medium text-stone-600 hover:text-emerald-800">
        <ArrowLeft className="size-4" aria-hidden="true" /> All attractions
      </Link>

      <div className="mt-4 grid gap-8 lg:grid-cols-[minmax(0,3fr)_minmax(0,2fr)]">
        <div>
          <PlacePhoto place={place} className="h-64 rounded-2xl sm:h-80" />
          <div className="mt-5 flex flex-col gap-3">
            <CategoryPills place={place} />
            <h1 className="text-3xl font-bold tracking-tight">{place.name}</h1>
            <PlaceMeta place={place} />
            {place.address && (
              <p className="flex items-start gap-1.5 text-sm text-stone-600">
                <MapPin className="mt-0.5 size-4 shrink-0 text-stone-400" aria-hidden="true" />
                {place.address}
              </p>
            )}
          </div>
          {place.description ? (
            <p className="mt-5 leading-relaxed text-stone-700">{place.description}</p>
          ) : (
            <p className="mt-5 text-stone-500">No description yet.</p>
          )}
          {place.photo_credit && (
            <p className="mt-4 text-xs text-stone-500">
              Photo: {place.photo_credit}
              {place.photo_license && ` (${place.photo_license})`}
              {place.photo_source_url && (
                <>
                  {' · '}
                  <a href={place.photo_source_url} target="_blank" rel="noreferrer" className="underline hover:text-emerald-800">
                    Wikimedia Commons
                  </a>
                </>
              )}
              {' · resized'}
            </p>
          )}
        </div>

        <aside className="flex flex-col gap-5">
          {isHotel ? (
            <button
              type="button"
              onClick={() => setHotel(place.id)}
              aria-pressed={draft.hotelId === place.id}
              className="rounded-xl bg-emerald-700 px-4 py-2 text-sm font-semibold text-white hover:bg-emerald-800"
            >
              {draft.hotelId === place.id ? 'Your hotel' : 'Stay here'}
            </button>
          ) : (
            <AddToTripButton selected={draft.placeIds.includes(place.id)} onToggle={() => toggleAttraction(place.id)} />
          )}

          <RouteMap markers={markers} className="h-64" />

          <section className="rounded-2xl border border-stone-200 bg-white p-5">
            <h2 className="font-semibold">Opening hours</h2>
            {place.opening_hours.length === 0 ? (
              <p className="mt-2 text-sm text-stone-500">No opening hours on record — assumed open all day.</p>
            ) : (
              <table className="mt-3 w-full text-sm">
                <tbody>
                  {WEEKDAYS.map((name, weekday) => {
                    const day = hours.get(weekday)
                    return (
                      <tr key={name} className="border-t border-stone-100">
                        <th scope="row" className="py-1.5 text-left font-medium text-stone-700">
                          {name}
                        </th>
                        <td className={`py-1.5 text-right ${day ? '' : 'text-stone-400'}`}>
                          {day ? `${shortClock(day.opens_at)} – ${shortClock(day.closes_at)}` : 'Closed'}
                        </td>
                      </tr>
                    )
                  })}
                </tbody>
              </table>
            )}
            <p className="mt-3 text-xs text-stone-500">Hours come from the original 2017 dataset; check before you go.</p>
          </section>
        </aside>
      </div>
    </div>
  )
}
