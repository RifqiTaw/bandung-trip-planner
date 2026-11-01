import type { Place } from '../api'

// Placeholder look per primary category, used until a licensed photo is attached.
const PLACEHOLDERS: Record<string, { gradient: string; icon: string }> = {
  nature: { gradient: 'from-emerald-500 to-teal-700', icon: '⛰️' },
  shopping: { gradient: 'from-amber-400 to-orange-600', icon: '🛍️' },
  'culture-heritage': { gradient: 'from-rose-500 to-red-700', icon: '🏛️' },
  education: { gradient: 'from-sky-500 to-indigo-700', icon: '🔭' },
  activities: { gradient: 'from-lime-500 to-green-700', icon: '🎯' },
  history: { gradient: 'from-stone-500 to-stone-700', icon: '📜' },
  'theme-parks': { gradient: 'from-fuchsia-500 to-purple-700', icon: '🎡' },
}
const FALLBACK = { gradient: 'from-slate-500 to-slate-700', icon: '📍' }

// Credit overlays need room: small thumbnails leave them out and rely on the credit on the place's own page.
export function PlacePhoto({ place, className = '', showCredit = true }: { place: Place; className?: string; showCredit?: boolean }) {
  if (place.photo_url) {
    return (
      <figure className={`relative overflow-hidden ${className}`}>
        <img src={place.photo_url} alt={place.name} className="h-full w-full object-cover" loading="lazy" />
        {showCredit && place.photo_credit && (
          <figcaption className="absolute right-1 bottom-1 rounded bg-black/50 px-1.5 text-[10px] text-white">
            {place.photo_credit}
          </figcaption>
        )}
      </figure>
    )
  }

  const { gradient, icon } = PLACEHOLDERS[place.categories[0]?.slug] ?? FALLBACK
  return (
    <div
      className={`flex items-center justify-center bg-linear-to-br ${gradient} ${className}`}
      role="img"
      aria-label={`${place.name} (no photo yet)`}
    >
      <span className="text-4xl drop-shadow" aria-hidden="true">
        {icon}
      </span>
    </div>
  )
}
