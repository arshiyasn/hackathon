import { useEffect, useMemo, useRef } from 'react';
import { MapContainer, Marker, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import L from 'leaflet';
import { KUPPAM_CENTER } from '../../utils/constants';

// Clean inline SVG marker so Vite bundling never breaks default Leaflet PNG icon URLs
const pinIcon = L.divIcon({
  className: 'civicfix-pin-icon',
  html: `<div style="width:26px;height:26px;border-radius:9999px;background:#0D9488;border:3px solid #0F172A;box-shadow:0 4px 12px rgba(15,23,42,0.35);"></div>`,
  iconSize: [26, 26],
  iconAnchor: [13, 13],
});

function ClickHandler({ onPick }) {
  useMapEvents({
    click(e) {
      onPick(Number(e.latlng.lat.toFixed(6)), Number(e.latlng.lng.toFixed(6)));
    },
  });
  return null;
}

function Recenter({ lat, lng }) {
  const map = useMap();
  useEffect(() => {
    map.setView([lat, lng], Math.max(map.getZoom(), 14), { animate: true });
  }, [lat, lng, map]);
  return null;
}

export function LocationPickerMap({ latitude, longitude, onChange, height = '300px' }) {
  const lat = Number(latitude) || KUPPAM_CENTER.lat;
  const lng = Number(longitude) || KUPPAM_CENTER.lng;
  const markerRef = useRef(null);

  const eventHandlers = useMemo(
    () => ({
      dragend() {
        const marker = markerRef.current;
        if (marker) {
          const pos = marker.getLatLng();
          onChange(Number(pos.lat.toFixed(6)), Number(pos.lng.toFixed(6)));
        }
      },
    }),
    [onChange]
  );

  return (
    <div className="w-full rounded-xl overflow-hidden border border-civic-border" style={{ height }}>
      <MapContainer
        center={[lat, lng]}
        zoom={14}
        style={{ width: '100%', height: '100%' }}
        scrollWheelZoom
      >
        <TileLayer
          attribution='&copy; OpenStreetMap contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <Recenter lat={lat} lng={lng} />
        <ClickHandler onPick={onChange} />
        <Marker
          draggable
          ref={markerRef}
          position={[lat, lng]}
          icon={pinIcon}
          eventHandlers={eventHandlers}
        />
      </MapContainer>
    </div>
  );
}
