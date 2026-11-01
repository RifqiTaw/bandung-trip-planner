import { BedDouble, Search, Sparkles } from 'lucide-react'
import { useState, type FormEvent, type ReactNode } from 'react'
import { useNavigate } from 'react-router'
import type { Weights } from '../api'
import { useDraft } from '../lib/draftContext'
import { formatDuration, formatPrice, todayIso } from '../lib/format'
import { MAX_DAYS, MAX_PLACES, buildRequest, toSearchParams } from '../lib/tripRequest'
import { useAttractions, useHotels } from '../queries'

function Step({ number, title, hint, children }: { number: number; title: string; hint?: string; children: ReactNode }) {
  return (
    <section className="rounded-2xl border border-stone-200 bg-white p-5 shadow-sm sm:p-6">
      <h2 className="flex items-center gap-3 text-lg font-semibold">
        <span className="grid size-7 place-items-center rounded-full bg-emerald-700 text-sm text-white">{number}</span>
        {title}
      </h2>
      {hint && <p className="mt-1 ml-10 text-sm text-stone-500">{hint}</p>}
      <div className="mt-4">{children}</div>
    </section>
  )
}

const WEIGHT_FIELDS: { key: keyof Weights; label: string; help: string }[] = [
  { key: 'rating', label: 'Highly rated', help: 'Favour attractions with better ratings' },
  { key: 'price', label: 'Cheap tickets', help: 'Favour attractions that cost less' },
  { key: 'time', label: 'Short visits', help: 'Favour attractions you can see quickly' },
]

export function PlannerPage() {
  const navigate = useNavigate()
  const { draft, setHotel, setAttractions, toggleAttraction, updateSettings } = useDraft()
  const hotels = useHotels()
  const attractions = useAttractions()
  const [hotelQuery, setHotelQuery] = useState('')
  const { settings } = draft

  const windowError = settings.dayStart >= settings.dayEnd
  const ready = draft.hotelId !== null && draft.placeIds.length > 0 && !windowError
  const visibleHotels = (hotels.data ?? []).filter((hotel) =>
    hotel.name.toLowerCase().includes(hotelQuery.trim().toLowerCase()),
  )

  function submit(event: FormEvent) {
    event.preventDefault()
    if (draft.hotelId === null || !ready) return
    navigate(`/trip?${toSearchParams(buildRequest(draft.hotelId, draft.placeIds, settings))}`)
  }

  return (
    <form onSubmit={submit} className="mx-auto max-w-3xl px-4 pt-8">
      <h1 className="text-3xl font-bold tracking-tight">Plan your trip</h1>
      <p className="mt-1 text-stone-600">Four quick choices. You can change anything and plan again.</p>

      <div className="mt-6 flex flex-col gap-5">
        <Step number={1} title="Where are you staying?" hint="Every day starts and ends here.">
          <label className="relative block">
            <span className="sr-only">Search hotels</span>
            <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-stone-400" aria-hidden="true" />
            <input
              type="search"
              value={hotelQuery}
              onChange={(event) => setHotelQuery(event.target.value)}
              placeholder="Search hotels"
              className="w-full rounded-xl border border-stone-300 py-2 pr-3 pl-9 text-sm"
            />
          </label>
          {hotels.isPending && <p className="mt-3 text-sm text-stone-500">Loading hotels…</p>}
          {hotels.error && <p className="mt-3 text-sm text-red-700">Could not load hotels: {hotels.error.message}</p>}
          <fieldset className="mt-3 grid max-h-72 gap-2 overflow-y-auto pr-1 sm:grid-cols-2">
            <legend className="sr-only">Hotel</legend>
            {visibleHotels.map((hotel) => (
              <label key={hotel.id} className="relative cursor-pointer">
                <input
                  type="radio"
                  name="hotel"
                  checked={draft.hotelId === hotel.id}
                  onChange={() => setHotel(hotel.id)}
                  className="peer sr-only"
                />
                <span className="flex items-start gap-3 rounded-xl border border-stone-200 p-3 text-sm transition-colors peer-checked:border-emerald-600 peer-checked:bg-emerald-50 peer-focus-visible:ring-2 peer-focus-visible:ring-emerald-600 hover:border-stone-400">
                  <BedDouble className="mt-0.5 size-4 shrink-0 text-stone-400" aria-hidden="true" />
                  <span>
                    <span className="block font-medium">{hotel.name}</span>
                    <span className="block text-xs text-stone-500">
                      {hotel.rating ? `★ ${hotel.rating.toFixed(1)}` : 'Not rated'}
                    </span>
                  </span>
                </span>
              </label>
            ))}
          </fieldset>
          {hotels.data && visibleHotels.length === 0 && <p className="mt-3 text-sm text-stone-500">No hotels match.</p>}
        </Step>

        <Step number={2} title="What do you want to see?" hint={`Choose up to ${MAX_PLACES}. Not everything may fit — you will see what was left out and why.`}>
          <div className="mb-3 flex items-center justify-between text-sm">
            <span className="font-medium">{draft.placeIds.length} selected</span>
            <span className="flex gap-3">
              <button
                type="button"
                className="font-medium text-emerald-800 hover:underline"
                onClick={() => setAttractions((attractions.data ?? []).map((place) => place.id))}
              >
                Select all
              </button>
              <button type="button" className="font-medium text-stone-600 hover:underline" onClick={() => setAttractions([])}>
                Clear
              </button>
            </span>
          </div>
          {attractions.isPending && <p className="text-sm text-stone-500">Loading attractions…</p>}
          {attractions.error && <p className="text-sm text-red-700">Could not load attractions: {attractions.error.message}</p>}
          <fieldset className="grid gap-2 sm:grid-cols-2">
            <legend className="sr-only">Attractions</legend>
            {(attractions.data ?? []).map((place) => (
              <label key={place.id} className="relative cursor-pointer">
                <input
                  type="checkbox"
                  checked={draft.placeIds.includes(place.id)}
                  onChange={() => toggleAttraction(place.id)}
                  className="peer sr-only"
                />
                <span className="block rounded-xl border border-stone-200 p-3 text-sm transition-colors peer-checked:border-emerald-600 peer-checked:bg-emerald-50 peer-focus-visible:ring-2 peer-focus-visible:ring-emerald-600 hover:border-stone-400">
                  <span className="block font-medium">{place.name}</span>
                  <span className="block text-xs text-stone-500">
                    {place.categories.map((c) => c.name).join(' · ')}
                  </span>
                  <span className="mt-1 block text-xs text-stone-500">
                    {place.rating ? `★ ${place.rating.toFixed(1)} · ` : ''}
                    {formatPrice(place.ticket_price)} · {formatDuration(place.visit_minutes ?? 60)}
                  </span>
                </span>
              </label>
            ))}
          </fieldset>
        </Step>

        <Step number={3} title="When are you going?">
          <div className="grid gap-5 sm:grid-cols-2">
            <label className="block text-sm font-medium">
              First day
              <input
                type="date"
                min={todayIso()}
                value={settings.startDate}
                onChange={(event) => event.target.value && updateSettings({ startDate: event.target.value })}
                className="mt-1 block w-full rounded-xl border border-stone-300 px-3 py-2"
              />
              <span className="mt-1 block text-xs font-normal text-stone-500">
                Opening hours differ per weekday, so the date changes what fits.
              </span>
            </label>

            <fieldset>
              <legend className="text-sm font-medium">Number of days</legend>
              <div className="mt-1 flex gap-1.5">
                {Array.from({ length: MAX_DAYS }, (_, i) => i + 1).map((days) => (
                  <button
                    key={days}
                    type="button"
                    aria-pressed={settings.days === days}
                    onClick={() => updateSettings({ days })}
                    className={`size-10 rounded-xl border text-sm font-semibold transition-colors ${
                      settings.days === days
                        ? 'border-emerald-700 bg-emerald-700 text-white'
                        : 'border-stone-300 hover:border-emerald-600'
                    }`}
                  >
                    {days}
                  </button>
                ))}
              </div>
            </fieldset>

            <label className="block text-sm font-medium">
              Start each day at
              <input
                type="time"
                value={settings.dayStart}
                onChange={(event) => event.target.value && updateSettings({ dayStart: event.target.value })}
                className="mt-1 block w-full rounded-xl border border-stone-300 px-3 py-2"
              />
            </label>
            <label className="block text-sm font-medium">
              Be back at the hotel by
              <input
                type="time"
                value={settings.dayEnd}
                onChange={(event) => event.target.value && updateSettings({ dayEnd: event.target.value })}
                aria-invalid={windowError}
                className="mt-1 block w-full rounded-xl border border-stone-300 px-3 py-2"
              />
            </label>
          </div>
          {windowError && (
            <p role="alert" className="mt-3 text-sm text-red-700">
              The day must end after it starts.
            </p>
          )}
        </Step>

        <Step
          number={4}
          title="What matters most?"
          hint="When there is not room for everything, these decide which attractions are kept."
        >
          <div className="grid gap-4">
            {WEIGHT_FIELDS.map(({ key, label, help }) => (
              <label key={key} className="block">
                <span className="flex items-baseline justify-between text-sm font-medium">
                  {label}
                  <span className="text-stone-500">{Math.round(settings.weights[key] * 100)}%</span>
                </span>
                <input
                  type="range"
                  min={0}
                  max={1}
                  step={0.1}
                  value={settings.weights[key]}
                  onChange={(event) =>
                    updateSettings({ weights: { ...settings.weights, [key]: Number(event.target.value) } })
                  }
                  className="mt-1 w-full accent-emerald-700"
                />
                <span className="text-xs text-stone-500">{help}</span>
              </label>
            ))}
          </div>
        </Step>
      </div>

      <div className="sticky bottom-0 z-20 -mx-4 mt-6 border-t border-stone-200 bg-white/90 px-4 py-3 backdrop-blur">
        <div className="mx-auto flex max-w-3xl items-center justify-between gap-4">
          <p className="text-sm text-stone-600" aria-live="polite">
            {draft.hotelId === null
              ? 'Choose a hotel to continue.'
              : draft.placeIds.length === 0
                ? 'Choose at least one attraction.'
                : `${draft.placeIds.length} attractions · ${settings.days} ${settings.days === 1 ? 'day' : 'days'}`}
          </p>
          <button
            type="submit"
            disabled={!ready}
            className="inline-flex items-center gap-2 rounded-xl bg-emerald-700 px-5 py-2.5 font-semibold text-white transition-colors hover:bg-emerald-800 disabled:cursor-not-allowed disabled:bg-stone-300"
          >
            <Sparkles className="size-4" aria-hidden="true" />
            Plan my trip
          </button>
        </div>
      </div>
    </form>
  )
}
