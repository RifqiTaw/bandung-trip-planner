import { ArrowRight, Search } from 'lucide-react'
import { useMemo, useState } from 'react'
import { Link } from 'react-router'
import { PlaceCard } from '../components/PlaceCard'
import { useDraft } from '../lib/draftContext'
import { useAttractions } from '../queries'

export function ExplorePage() {
  const { data: places, isPending, error, refetch } = useAttractions()
  const { draft, toggleAttraction } = useDraft()
  const [query, setQuery] = useState('')
  const [category, setCategory] = useState<string | null>(null)

  const categories = useMemo(() => {
    const counts = new Map<string, { name: string; count: number }>()
    for (const place of places ?? []) {
      for (const { slug, name } of place.categories) {
        counts.set(slug, { name, count: (counts.get(slug)?.count ?? 0) + 1 })
      }
    }
    return [...counts].sort((a, b) => a[1].name.localeCompare(b[1].name))
  }, [places])

  const visible = (places ?? []).filter(
    (place) =>
      (!category || place.categories.some((c) => c.slug === category)) &&
      place.name.toLowerCase().includes(query.trim().toLowerCase()),
  )

  return (
    <>
      <section className="bg-linear-to-br from-emerald-800 to-teal-700 text-white">
        <div className="mx-auto max-w-6xl px-4 py-12 sm:py-16">
          <h1 className="max-w-2xl text-3xl font-bold tracking-tight sm:text-4xl">Plan a multi-day trip around Bandung</h1>
          <p className="mt-3 max-w-2xl text-emerald-50/90">
            Pick the places you want to see and where you are staying. You get a day-by-day route that respects
            opening hours and keeps the driving short.
          </p>
          <Link
            to="/plan"
            className="mt-6 inline-flex items-center gap-2 rounded-xl bg-amber-400 px-5 py-2.5 font-semibold text-stone-900 hover:bg-amber-300"
          >
            {draft.placeIds.length > 0 ? `Continue with ${draft.placeIds.length} selected` : 'Start planning'}
            <ArrowRight className="size-4" aria-hidden="true" />
          </Link>
        </div>
      </section>

      <section className="mx-auto max-w-6xl px-4 py-8">
        <div className="flex flex-col gap-4 sm:flex-row sm:items-center sm:justify-between">
          <h2 className="text-xl font-semibold">Attractions</h2>
          <label className="relative block sm:w-72">
            <span className="sr-only">Search attractions</span>
            <Search className="absolute top-1/2 left-3 size-4 -translate-y-1/2 text-stone-400" aria-hidden="true" />
            <input
              type="search"
              value={query}
              onChange={(event) => setQuery(event.target.value)}
              placeholder="Search attractions"
              className="w-full rounded-xl border border-stone-300 bg-white py-2 pr-3 pl-9 text-sm"
            />
          </label>
        </div>

        <div className="mt-4 flex flex-wrap gap-2" role="group" aria-label="Filter by category">
          {[['', { name: 'All', count: places?.length ?? 0 }] as const, ...categories].map(([slug, { name, count }]) => {
            const active = (category ?? '') === slug
            return (
              <button
                key={slug}
                type="button"
                aria-pressed={active}
                onClick={() => setCategory(slug || null)}
                className={`rounded-full border px-3.5 py-1.5 text-sm font-medium transition-colors ${
                  active
                    ? 'border-emerald-700 bg-emerald-700 text-white'
                    : 'border-stone-300 bg-white text-stone-700 hover:border-emerald-600'
                }`}
              >
                {name} <span className={active ? 'text-emerald-100' : 'text-stone-400'}>{count}</span>
              </button>
            )
          })}
        </div>

        <div className="mt-6" aria-live="polite">
          {isPending && <p className="text-stone-500">Loading attractions…</p>}
          {error && (
            <p className="text-red-700">
              Could not load attractions ({error.message}).{' '}
              <button type="button" onClick={() => refetch()} className="font-semibold underline">
                Try again
              </button>
            </p>
          )}
          {places && visible.length === 0 && <p className="text-stone-500">No attractions match your search.</p>}
        </div>

        <ul className="grid gap-5 sm:grid-cols-2 lg:grid-cols-3">
          {visible.map((place) => (
            <li key={place.id} className="flex">
              <PlaceCard
                place={place}
                selected={draft.placeIds.includes(place.id)}
                onToggle={() => toggleAttraction(place.id)}
              />
            </li>
          ))}
        </ul>
      </section>
    </>
  )
}
