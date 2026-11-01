import { Check, Clock, Plus, Star, Ticket } from 'lucide-react'
import { Link } from 'react-router'
import type { Place } from '../api'
import { formatDuration, formatPrice } from '../lib/format'
import { PlacePhoto } from './PlacePhoto'

export function PlaceMeta({ place }: { place: Place }) {
  return (
    <dl className="flex flex-wrap gap-x-4 gap-y-1 text-sm text-stone-600">
      <div className="flex items-center gap-1">
        <dt className="sr-only">Rating</dt>
        <Star className="size-4 fill-amber-400 text-amber-400" aria-hidden="true" />
        <dd>{place.rating ? place.rating.toFixed(1) : 'Not rated'}</dd>
      </div>
      <div className="flex items-center gap-1">
        <dt className="sr-only">Ticket</dt>
        <Ticket className="size-4 text-stone-400" aria-hidden="true" />
        <dd>{formatPrice(place.ticket_price)}</dd>
      </div>
      <div className="flex items-center gap-1">
        <dt className="sr-only">Typical visit</dt>
        <Clock className="size-4 text-stone-400" aria-hidden="true" />
        <dd title={place.visit_minutes ? undefined : 'Estimated: no visit time recorded'}>
          {place.visit_minutes ? formatDuration(place.visit_minutes) : '~1 h'}
        </dd>
      </div>
    </dl>
  )
}

export function CategoryPills({ place }: { place: Place }) {
  return (
    <ul className="flex flex-wrap gap-1.5">
      {place.categories.map((category) => (
        <li key={category.id} className="rounded-full bg-emerald-50 px-2.5 py-0.5 text-xs font-medium text-emerald-800">
          {category.name}
        </li>
      ))}
    </ul>
  )
}

export function AddToTripButton({
  selected,
  onToggle,
  className = '',
}: {
  selected: boolean
  onToggle: () => void
  className?: string
}) {
  return (
    <button
      type="button"
      aria-pressed={selected}
      onClick={onToggle}
      className={`inline-flex items-center justify-center gap-2 rounded-xl px-4 py-2 text-sm font-semibold transition-colors ${
        selected
          ? 'bg-emerald-700 text-white hover:bg-emerald-800'
          : 'border border-stone-300 bg-white text-stone-800 hover:border-emerald-600 hover:text-emerald-800'
      } ${className}`}
    >
      {selected ? <Check className="size-4" aria-hidden="true" /> : <Plus className="size-4" aria-hidden="true" />}
      {selected ? 'In your trip' : 'Add to trip'}
    </button>
  )
}

export function PlaceCard({ place, selected, onToggle }: { place: Place; selected: boolean; onToggle: () => void }) {
  return (
    <article
      className={`flex w-full flex-col overflow-hidden rounded-2xl border bg-white shadow-sm transition hover:shadow-md ${
        selected ? 'border-emerald-600 ring-1 ring-emerald-600' : 'border-stone-200'
      }`}
    >
      <Link to={`/places/${place.slug}`} tabIndex={-1} aria-hidden="true">
        <PlacePhoto place={place} className="h-44" />
      </Link>
      <div className="flex flex-1 flex-col gap-3 p-4">
        <CategoryPills place={place} />
        <h3 className="text-lg leading-snug font-semibold">
          <Link to={`/places/${place.slug}`} className="hover:text-emerald-800 hover:underline">
            {place.name}
          </Link>
        </h3>
        <PlaceMeta place={place} />
        <AddToTripButton selected={selected} onToggle={onToggle} className="mt-auto" />
      </div>
    </article>
  )
}
