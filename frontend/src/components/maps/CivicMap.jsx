import { useEffect, useMemo, useState } from 'react';
import { Circle, CircleMarker, MapContainer, Popup, TileLayer, useMap, useMapEvents } from 'react-leaflet';
import { KUPPAM_CENTER, STATUS_STYLES } from '../../utils/constants';
import { formatDate } from '../../utils/formatters';
import { AuthImage } from '../common/AuthImage';

function FitBoundsHelper({ features }) {
  const map = useMap();
  useEffect(() => {
    if (!features || features.length === 0) return;
    const coords = features
      .map((f) => f?.geometry?.coordinates)
      .filter((c) => Array.isArray(c) && c.length === 2)
      .map(([lng, lat]) => [lat, lng]);
    if (coords.length === 1) {
      map.setView(coords[0], 15, { animate: true });
    } else if (coords.length > 1) {
      map.fitBounds(coords, { padding: [36, 36], maxZoom: 15 });
    }
  }, [features, map]);
  return null;
}

function ZoomWatcher({ onZoom }) {
  useMapEvents({
    zoomend(e) {
      onZoom(e.target.getZoom());
    },
  });
  return null;
}

function ClusterZoomMarker({ lat, lng, count, features, onZoomToCluster }) {
  const map = useMap();
  return (
    <CircleMarker
      center={[lat, lng]}
      radius={Math.min(28, 13 + count * 2)}
      pathOptions={{
        color: '#0F172A',
        weight: 2,
        fillColor: '#0D9488',
        fillOpacity: 0.85,
      }}
      eventHandlers={{
        click: () => {
          const coords = features.map((f) => [f.geometry.coordinates[1], f.geometry.coordinates[0]]);
          map.fitBounds(coords, { padding: [48, 48], maxZoom: 17 });
          if (onZoomToCluster) onZoomToCluster(features);
        },
      }}
    >
      <Popup>
        <div className="text-xs space-y-1">
          <div className="font-heading font-bold text-navy">{count} nearby complaints</div>
          <p className="text-slate-600">Click cluster to zoom in and inspect individual markers.</p>
        </div>
      </Popup>
    </CircleMarker>
  );
}

export function CivicMap({
  geojson,
  height = '420px',
  showPopups = true,
  fitToFeatures = true,
  enableClustering = false,
  showHeatmap = false,
  onSelectFeature,
}) {
  const [zoom, setZoom] = useState(KUPPAM_CENTER.zoom);

  // Deduplicate strictly by complaint id / tracking_code to prevent duplicate markers
  const features = useMemo(() => {
    const raw = geojson?.features || [];
    const seen = new Set();
    return raw.filter((f) => {
      const key = f?.properties?.id || f?.properties?.tracking_code;
      if (!key || seen.has(key)) return false;
      seen.add(key);
      return true;
    });
  }, [geojson]);

  // Pure-JS spatial grid clustering when enabled and zoom < 16
  const clusters = useMemo(() => {
    if (!enableClustering || zoom >= 16 || features.length <= 1) return null;
    const cellSize = zoom <= 11 ? 0.04 : zoom <= 13 ? 0.012 : zoom <= 14 ? 0.005 : 0.0025;
    const map = new Map();
    features.forEach((f) => {
      const [lng, lat] = f.geometry?.coordinates || [];
      if (typeof lat !== 'number' || typeof lng !== 'number') return;
      const key = `${Math.floor(lat / cellSize)}:${Math.floor(lng / cellSize)}`;
      if (!map.has(key)) map.set(key, []);
      map.get(key).push(f);
    });
    return Array.from(map.values());
  }, [enableClustering, zoom, features]);

  // Compute local heatmap density points from actual stored coordinates
  const heatPoints = useMemo(() => {
    if (!showHeatmap) return [];
    const bucket = new Map();
    features.forEach((f) => {
      const [lng, lat] = f.geometry?.coordinates || [];
      if (typeof lat !== 'number' || typeof lng !== 'number') return;
      const key = `${lat.toFixed(3)}:${lng.toFixed(3)}`;
      if (!bucket.has(key)) bucket.set(key, { lat: 0, lng: 0, count: 0 });
      const b = bucket.get(key);
      b.lat += lat;
      b.lng += lng;
      b.count += 1;
    });
    return Array.from(bucket.values()).map((b) => ({
      lat: b.lat / b.count,
      lng: b.lng / b.count,
      count: b.count,
    }));
  }, [showHeatmap, features]);

  const renderSingleMarker = (feature) => {
    const [lng, lat] = feature.geometry?.coordinates || [];
    if (typeof lat !== 'number' || typeof lng !== 'number') return null;
    const p = feature.properties || {};
    const statusStyle = STATUS_STYLES[p.status] || STATUS_STYLES.submitted;

    return (
      <CircleMarker
        key={p.id || p.tracking_code}
        center={[lat, lng]}
        radius={9}
        pathOptions={{
          color: '#FFFFFF',
          weight: 2,
          fillColor: statusStyle.hex,
          fillOpacity: 0.92,
        }}
        eventHandlers={onSelectFeature ? { click: () => onSelectFeature(feature) } : undefined}
      >
        {showPopups && (
          <Popup>
            <div className="min-w-[230px] space-y-1.5 text-slate-700">
              <div className="flex items-center justify-between gap-2">
                <span className="font-heading font-bold text-xs text-navy">{p.tracking_code}</span>
                <span
                  className="text-[10px] font-semibold px-2 py-0.5 rounded-full text-white"
                  style={{ backgroundColor: statusStyle.hex }}
                >
                  {statusStyle.label}
                </span>
              </div>
              <p className="font-semibold text-sm text-navy leading-snug">{p.title}</p>
              {p.description && (
                <p className="text-xs text-slate-600 line-clamp-2">{p.description}</p>
              )}
              <div className="text-xs text-slate-500 space-y-0.5 pt-0.5">
                <div>Category: <span className="text-slate-700 font-medium">{p.category}</span></div>
                <div>Priority: <span className="text-slate-700 font-medium capitalize">{p.priority}</span></div>
                {p.assigned_officer_name && (
                  <div>Officer: <span className="text-slate-700 font-medium">{p.assigned_officer_name}</span></div>
                )}
                {p.department_name && (
                  <div>Dept: <span className="text-slate-700 font-medium">{p.department_name}</span></div>
                )}
                <div>Reported: {formatDate(p.created_at)}</div>
              </div>
              {p.image_url && (
                <AuthImage
                  src={p.image_url}
                  alt={p.title}
                  className="w-full h-24 object-cover rounded-lg mt-1.5 border border-slate-200"
                />
              )}
            </div>
          </Popup>
        )}
      </CircleMarker>
    );
  };

  return (
    <div className="w-full rounded-card overflow-hidden border border-civic-border shadow-card" style={{ height }}>
      <MapContainer
        center={[KUPPAM_CENTER.lat, KUPPAM_CENTER.lng]}
        zoom={KUPPAM_CENTER.zoom}
        style={{ width: '100%', height: '100%' }}
        scrollWheelZoom
      >
        <TileLayer
          attribution='&copy; <a href="https://www.openstreetmap.org/copyright">OpenStreetMap</a> contributors'
          url="https://{s}.tile.openstreetmap.org/{z}/{x}/{y}.png"
        />
        <ZoomWatcher onZoom={setZoom} />
        {fitToFeatures && <FitBoundsHelper features={features} />}

        {/* Heatmap density layer */}
        {showHeatmap &&
          heatPoints.map((pt, idx) => (
            <Circle
              key={`heat-${idx}`}
              center={[pt.lat, pt.lng]}
              radius={180 + pt.count * 120}
              pathOptions={{
                stroke: false,
                fillColor: pt.count >= 3 ? '#DC2626' : pt.count === 2 ? '#F59E0B' : '#06B6D4',
                fillOpacity: Math.min(0.45, 0.16 + pt.count * 0.08),
              }}
            />
          ))}

        {/* Clustered or individual markers */}
        {clusters
          ? clusters.map((group, idx) => {
              if (group.length === 1) return renderSingleMarker(group[0]);
              const avgLat =
                group.reduce((s, f) => s + f.geometry.coordinates[1], 0) / group.length;
              const avgLng =
                group.reduce((s, f) => s + f.geometry.coordinates[0], 0) / group.length;
              return (
                <ClusterZoomMarker
                  key={`cluster-${idx}`}
                  lat={avgLat}
                  lng={avgLng}
                  count={group.length}
                  features={group}
                />
              );
            })
          : features.map(renderSingleMarker)}
      </MapContainer>
    </div>
  );
}
