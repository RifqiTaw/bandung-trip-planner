import { Compass } from 'lucide-react'
import { useEffect } from 'react'
import { Link, NavLink, Outlet, useLocation } from 'react-router'
import { useDraft } from '../lib/draftContext'

const navClass = ({ isActive }: { isActive: boolean }) =>
  `flex items-center gap-2 rounded-full px-3 py-1.5 text-sm font-medium whitespace-nowrap transition-colors sm:px-3.5 ${
    isActive ? 'bg-emerald-700 text-white' : 'text-stone-600 hover:bg-stone-200/70'
  }`

export function Layout() {
  const { pathname } = useLocation()
  const { draft } = useDraft()

  useEffect(() => {
    window.scrollTo(0, 0)
  }, [pathname])

  return (
    <div className="flex min-h-screen flex-col">
      <header className="sticky top-0 z-30 border-b border-stone-200 bg-stone-50/90 backdrop-blur">
        <div className="mx-auto flex h-14 max-w-6xl items-center justify-between px-4">
          <Link to="/" aria-label="Wisata Planner, home" className="flex items-center gap-2 font-semibold tracking-tight">
            <span className="grid size-8 shrink-0 place-items-center rounded-lg bg-emerald-700 text-white">
              <Compass className="size-5" aria-hidden="true" />
            </span>
            <span className="hidden whitespace-nowrap min-[460px]:inline">Wisata Planner</span>
          </Link>
          <nav aria-label="Main" className="flex items-center gap-1">
            <NavLink to="/" end className={navClass}>
              Explore
            </NavLink>
            <NavLink to="/plan" className={navClass}>
              Plan a trip
              {draft.placeIds.length > 0 && (
                <span className="grid min-w-5 place-items-center rounded-full bg-amber-400 px-1.5 text-xs font-bold text-stone-900">
                  <span className="sr-only">{draft.placeIds.length} attractions selected</span>
                  <span aria-hidden="true">{draft.placeIds.length}</span>
                </span>
              )}
            </NavLink>
          </nav>
        </div>
      </header>

      <main className="flex-1">
        <Outlet />
      </main>

      <footer className="border-t border-stone-200 py-6 text-center text-sm text-stone-500">
        Bandung trip planner · rebuilt from a master's thesis on Cheapest Insertion route recommendation
        <br />
        Photos from Wikimedia Commons, credited on each attraction's page.
      </footer>
    </div>
  )
}
