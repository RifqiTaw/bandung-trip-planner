import { useCallback, useEffect, useMemo, useState, type ReactNode } from 'react'
import { Context, type Draft } from './draftContext'
import { todayIso } from './format'
import { MAX_PLACES, defaultSettings, type Settings } from './tripRequest'

const STORAGE_KEY = 'wisata-planner:draft'

function load(): Draft {
  const fresh: Draft = { hotelId: null, placeIds: [], settings: defaultSettings() }
  try {
    const saved = JSON.parse(localStorage.getItem(STORAGE_KEY) ?? 'null') as Partial<Draft> | null
    if (!saved) return fresh
    const settings: Partial<Settings> = saved.settings ?? {}
    return {
      hotelId: Number.isInteger(saved.hotelId) ? (saved.hotelId as number) : null,
      placeIds: Array.isArray(saved.placeIds) ? saved.placeIds.filter(Number.isInteger).slice(0, MAX_PLACES) : [],
      settings: {
        ...fresh.settings,
        ...settings,
        // a start date in the past would only be rejected later; fall back to the default
        startDate: settings.startDate && settings.startDate >= todayIso() ? settings.startDate : fresh.settings.startDate,
        weights: { ...fresh.settings.weights, ...settings.weights },
      },
    }
  } catch {
    return fresh // storage unavailable or corrupted: start over
  }
}

export function DraftProvider({ children }: { children: ReactNode }) {
  const [draft, setDraft] = useState<Draft>(load)

  useEffect(() => {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(draft))
    } catch {
      // private mode or full storage: the draft just will not persist
    }
  }, [draft])

  const toggleAttraction = useCallback(
    (id: number) =>
      setDraft((current) => ({
        ...current,
        placeIds: current.placeIds.includes(id)
          ? current.placeIds.filter((existing) => existing !== id)
          : [...current.placeIds, id].slice(0, MAX_PLACES),
      })),
    [],
  )
  const setAttractions = useCallback(
    (ids: number[]) => setDraft((current) => ({ ...current, placeIds: ids.slice(0, MAX_PLACES) })),
    [],
  )
  const setHotel = useCallback((id: number) => setDraft((current) => ({ ...current, hotelId: id })), [])
  const updateSettings = useCallback(
    (patch: Partial<Settings>) => setDraft((current) => ({ ...current, settings: { ...current.settings, ...patch } })),
    [],
  )
  const replace = useCallback((next: Draft) => setDraft(next), [])

  const value = useMemo(
    () => ({ draft, toggleAttraction, setAttractions, setHotel, updateSettings, replace }),
    [draft, toggleAttraction, setAttractions, setHotel, updateSettings, replace],
  )
  return <Context.Provider value={value}>{children}</Context.Provider>
}
