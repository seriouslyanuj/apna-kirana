import { CircleMarker, MapContainer, TileLayer, useMapEvents } from 'react-leaflet'
import 'leaflet/dist/leaflet.css'

type Point = [number, number]

function PinPicker({ point, onSelect }: { point: Point | null; onSelect: (point: Point) => void }) {
  useMapEvents({ click: ({ latlng }) => onSelect([latlng.lat, latlng.lng]) })
  return point && <CircleMarker center={point} radius={8} pathOptions={{ color: '#166534', fillOpacity: 0.9 }} />
}

export default function AddressMap({ point, onSelect, tileUrl, attribution }: { point: Point | null; onSelect: (point: Point) => void; tileUrl: string; attribution?: string }) {
  return <MapContainer className="address-map" center={point || [25.3, 81.9]} zoom={point ? 15 : 6} scrollWheelZoom={false}>
    <TileLayer url={tileUrl} attribution={attribution} />
    <PinPicker point={point} onSelect={onSelect} />
  </MapContainer>
}
