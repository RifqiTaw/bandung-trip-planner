import { createContext, useContext } from 'react'
import type { Settings } from './tripRequest'

/** What the visitor has picked so far; kept in the browser so it survives a reload. */
export type Draft = {
  hotelId: number | null
  placeIds: number[]
  settings: Settings
}

export type DraftContext = {
  draft: Draft
  toggleAttraction: (id: number) => void
  setAttractions: (ids: number[]) => void
  setHotel: (id: number) => void
  updateSettings: (patch: Partial<Settings>) => void
  replace: (draft: Draft) => void
}

export const Context = createContext<DraftContext | null>(null)

export function useDraft(): DraftContext {
  const context = useContext(Context)
  if (!context) throw new Error('useDraft must be used inside <DraftProvider>')
  return context
}
