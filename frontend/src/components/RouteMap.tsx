import L from 'leaflet'
import { useEffect, useMemo } from 'react'
import { MapContainer, Marker, Polyline, TileLayer, Tooltip, useMap } from 'react-leaflet'

export type MapPoint = {
  id: string
  lat: number
  lng: number
  label: string // short text inside the pin: a stop number, or "H" for the hotel
  name: string
  kind: 'hotel' | 'stop'
}

// The public OpenStreetMap server is fine for development only. For real traffic build with VITE_TILE_URL
// (e.g. a MapTiler or Stadia URL with your key) and the provider's VITE_TILE_ATTRIBUTION. `||`: an empty
// build argument counts as unset.
const TILE_URL = import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'
const TILE_ATTRIBUTION =
  import.meta.env.VITE_TILE_ATTRIBUTION ||
  '&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'

// Pins are plain HTML so there are no marker image files to resolve through the bundler.
// `label` only ever holds a number or "H" (never user text), so it is safe to put in markup.
function pin({ label, kind }: Pick<MapPoint, 'label' | 'kind'>) {
  const color = kind === 'hotel' ? 'bg-stone-800' : 'bg-emerald-600'
  return L.divIcon({
    className: '',
    html: `<div class="flex size-8 items-center justify-center rounded-full border-2 border-white text-sm font-bold text-white shadow-md ${color}">${label}</div>`,
    iconSize: [32, 32],
    iconAnchor: [16, 16],
  })
}

function FitBounds({ coordinates }: { coordinates: [number, number][] }) {
  const map = useMap()
  // Only refit when the set of coordinates changes, not on every render.
  const key = coordinates.map((c) => c.join(',')).join(';')
  useEffect(() => {
    if (coordinates.length === 1) map.setView(coordinates[0], 14)
    else map.fitBounds(coordinates, { padding: [36, 36], maxZoom: 14 })
    // eslint-disable-next-line react-hooks/exhaustive-deps -- `key` stands in for `coordinates`
  }, [map, key])
  return null
}

/** Markers plus an optional dashed line through `path`. The line is straight, not the driving route. */
export function RouteMap({
  markers,
  path,
  className = 'h-80',
}: {
  markers: MapPoint[]
  path?: [number, number][]
  className?: string
}) {
  const coordinates = useMemo(() => markers.map((m): [number, number] => [m.lat, m.lng]), [markers])
  const icons = useMemo(() => markers.map((m) => pin(m)), [markers])

  return (
    <MapContainer
      center={coordinates[0] ?? [-6.9, 107.6]}
      zoom={11}
      scrollWheelZoom={false}
      className={`w-full overflow-hidden rounded-2xl border border-stone-200 ${className}`}
    >
      <TileLayer
        attribution={TILE_ATTRIBUTION}
        url={TILE_URL}
      />
      {path && path.length > 1 && (
        <Polyline positions={path} pathOptions={{ color: '#047857', weight: 3, opacity: 0.7, dashArray: '6 8' }} />
      )}
      {markers.map((marker, i) => (
        <Marker key={marker.id} position={[marker.lat, marker.lng]} icon={icons[i]}>
          <Tooltip direction="top" offset={[0, -14]}>
            {marker.name}
          </Tooltip>
        </Marker>
      ))}
      {coordinates.length > 0 && <FitBounds coordinates={coordinates} />}
    </MapContainer>
  )
}
