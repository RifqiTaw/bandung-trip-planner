import { useQuery } from '@tanstack/react-query'
import { fetchCategories, fetchPlace, fetchPlaces } from './api'

const FIVE_MINUTES = 5 * 60 * 1000

export const useAttractions = () =>
  useQuery({ queryKey: ['places', 'attraction'], queryFn: () => fetchPlaces('attraction'), staleTime: FIVE_MINUTES })

export const useHotels = () =>
  useQuery({ queryKey: ['places', 'hotel'], queryFn: () => fetchPlaces('hotel'), staleTime: FIVE_MINUTES })

export const useCategories = () =>
  useQuery({ queryKey: ['categories'], queryFn: fetchCategories, staleTime: FIVE_MINUTES })

export const usePlace = (slug: string) =>
  useQuery({ queryKey: ['place', slug], queryFn: () => fetchPlace(slug), staleTime: FIVE_MINUTES })
