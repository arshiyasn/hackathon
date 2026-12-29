import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  Filter,
  Flame,
  Layers,
  LayoutDashboard,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { CivicMap } from '../../components/maps/CivicMap';
import { AuthImage } from '../../components/common/AuthImage';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { ErrorBanner, LoadingState } from '../../components/common/States';
import { useAuth } from '../../context/AuthContext';
import { mapService } from '../../services/mapService';
import { departmentService } from '../../services/departmentService';
import { SlaBadge } from '../../components/common/SlaBadge';
import {
  CIVIC_CATEGORIES,
  COMPLAINT_STATUSES,
  PRIORITY_OPTIONS,
  ROLE_HOME_ROUTE,
} from '../../utils/constants';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function PublicMapPage() {
  const { user } = useAuth();
  const [geojson, setGeojson] = useState({ type: 'FeatureCollection', features: [] });
  const [departments, setDepartments] = useState([]);
  const [filters, setFilters] = useState({
    category: '',
    status: '',
    priority: '',
    department_id: '',
    date_from: '',
    date_to: '',
    search: '',
  });
  const [clustering, setClustering] = useState(true);
  const [heatmap, setHeatmap] = useState(false);
  const [autoRefresh, setAutoRefresh] = useState(false);
  const [selected, setSelected] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const loadMap = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await mapService.getGeoJson(filters);
      setGeojson(data);
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to load authorized complaint map.'));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadMap();
  }, [loadMap]);

  useEffect(() => {
    departmentService
      .list(false)
      .then((rows) => setDepartments(rows || []))
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!autoRefresh) return undefined;
    const timer = setInterval(loadMap, 30000);
    return () => clearInterval(timer);
  }, [autoRefresh, loadMap]);

  const navItems = useMemo(() => {
    const home = ROLE_HOME_ROUTE[user?.role] || '/admin';
    return [
      {
        label: user?.role === 'admin' ? 'Admin Control Center' : 'Assigned Work Queue',
        to: home,
        icon: LayoutDashboard,
        end: true,
      },
      { label: 'Authorized Map', to: '/map', icon: MapPin, end: true },
    ];
  }, [user?.role]);

  const hasFilters = Object.values(filters).some(Boolean);

  return (
    <DashboardLayout
      title="Authorized Complaint Map"
      subtitle={
        user?.role === 'admin'
          ? 'Complete municipal geospatial overview with clustering & heatmap'
          : 'Department-authorized complaint map with live filters'
      }
      navItems={navItems}
      headerAction={
        <div className="flex items-center gap-2">
          <label className="hidden sm:inline-flex items-center gap-1.5 text-xs font-medium text-slate-600 cursor-pointer px-2.5 py-1.5 rounded-lg border border-slate-200 bg-slate-50">
            <input
              type="checkbox"
              checked={autoRefresh}
              onChange={(e) => setAutoRefresh(e.target.checked)}
              className="rounded accent-civic-teal"
            />
            Auto-refresh (30s)
          </label>
          <button
            type="button"
            onClick={loadMap}
            aria-label="Refresh map"
            className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl bg-civic-teal text-white text-sm font-semibold hover:bg-civic-teal-dark"
          >
            <RefreshCw className="w-4 h-4" />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      }
    >
      <div className="space-y-5">
        {/* Filter & Layer Controls */}
        <div className="bg-white rounded-card border border-civic-border shadow-card p-4 space-y-3">
          <div className="flex flex-wrap items-center gap-2.5">
            <div className="flex items-center gap-1.5 text-xs font-bold uppercase text-navy mr-1">
              <Filter className="w-4 h-4 text-civic-teal" />
              Filters
            </div>
            <div className="relative flex-1 min-w-[200px]">
              <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                value={filters.search}
                onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                placeholder="Search ID, title, ward, or location..."
                className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>

            <select
              value={filters.category}
              onChange={(e) => setFilters({ ...filters, category: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">All Categories</option>
              {CIVIC_CATEGORIES.map((c) => (
                <option key={c} value={c}>{c}</option>
              ))}
            </select>

            <select
              value={filters.status}
              onChange={(e) => setFilters({ ...filters, status: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">All Statuses</option>
              {COMPLAINT_STATUSES.map((s) => (
                <option key={s.value} value={s.value}>{s.label}</option>
              ))}
            </select>

            <select
              value={filters.priority}
              onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">All Priorities</option>
              {PRIORITY_OPTIONS.map((p) => (
                <option key={p.value} value={p.value}>{p.label}</option>
              ))}
            </select>

            <select
              value={filters.department_id}
              onChange={(e) => setFilters({ ...filters, department_id: e.target.value })}
              className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
            >
              <option value="">All Departments</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          <div className="flex flex-wrap items-center gap-3 pt-2 border-t border-slate-100 text-xs">
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500">From:</span>
              <input
                type="date"
                value={filters.date_from}
                onChange={(e) => setFilters({ ...filters, date_from: e.target.value })}
                className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
              />
            </div>
            <div className="flex items-center gap-1.5">
              <span className="text-slate-500">To:</span>
              <input
                type="date"
                value={filters.date_to}
                onChange={(e) => setFilters({ ...filters, date_to: e.target.value })}
                className="rounded-lg border border-slate-300 px-2.5 py-1 text-xs"
              />
            </div>

            <button
              type="button"
              onClick={() => setClustering((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-semibold ${
                clustering
                  ? 'bg-teal-50 border-civic-teal text-civic-teal'
                  : 'bg-white border-slate-300 text-slate-600'
              }`}
            >
              <Layers className="w-3.5 h-3.5" />
              Clustering: {clustering ? 'On' : 'Off'}
            </button>

            <button
              type="button"
              onClick={() => setHeatmap((v) => !v)}
              className={`inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg border font-semibold ${
                heatmap
                  ? 'bg-red-50 border-red-400 text-red-700'
                  : 'bg-white border-slate-300 text-slate-600'
              }`}
            >
              <Flame className="w-3.5 h-3.5" />
              Heatmap: {heatmap ? 'On' : 'Off'}
            </button>

            {hasFilters && (
              <button
                type="button"
                onClick={() =>
                  setFilters({
                    category: '',
                    status: '',
                    priority: '',
                    department_id: '',
                    date_from: '',
                    date_to: '',
                    search: '',
                  })
                }
                className="font-semibold text-civic-teal hover:underline"
              >
                Clear filters
              </button>
            )}

            <span className="ml-auto text-slate-500">
              Showing <strong className="text-navy">{geojson.features?.length || 0}</strong>{' '}
              {(geojson.features?.length || 0) === 1 ? 'marker' : 'markers'}
            </span>
          </div>
        </div>

        {error && <ErrorBanner message={error} onRetry={loadMap} />}

        <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
          <div className="lg:col-span-8 space-y-3">
            {loading ? (
              <div className="bg-white rounded-card border border-civic-border h-[520px] flex items-center justify-center">
                <LoadingState message="Loading authorized complaint coordinates..." />
              </div>
            ) : (
              <CivicMap
                geojson={geojson}
                height="520px"
                enableClustering={clustering}
                showHeatmap={heatmap}
                onSelectFeature={(feature) => setSelected(feature.properties)}
              />
            )}

            {/* Required Marker Color Legend */}
            <div className="flex flex-wrap gap-4 px-1 text-xs text-slate-600">
              {[
                { label: 'Pending / Submitted / Verified', hex: '#EAB308' },
                { label: 'In Progress / Assigned', hex: '#2563EB' },
                { label: 'Resolved', hex: '#16A34A' },
                { label: 'Rejected', hex: '#DC2626' },
                { label: 'Withdrawn', hex: '#64748B' },
              ].map((item) => (
                <div key={item.label} className="inline-flex items-center gap-1.5">
                  <span className="w-2.5 h-2.5 rounded-full" style={{ backgroundColor: item.hex }} />
                  {item.label}
                </div>
              ))}
            </div>
          </div>

          <div className="lg:col-span-4">
            <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3 sticky top-20">
              <h2 className="font-heading font-semibold text-navy text-base">
                {selected ? 'Selected Complaint' : 'Select a Marker'}
              </h2>
              {selected ? (
                <div className="space-y-3 text-sm">
                  <div className="flex items-center justify-between gap-2">
                    <span className="font-mono font-bold text-xs text-civic-teal">
                      #{selected.tracking_code}
                    </span>
                    <StatusBadge status={selected.status} />
                  </div>
                  <h3 className="font-heading font-semibold text-navy">{selected.title}</h3>
                  {selected.description && (
                    <p className="text-xs text-slate-600 leading-relaxed">{selected.description}</p>
                  )}
                  {selected.image_url && (
                    <AuthImage
                      src={selected.image_url}
                      alt={selected.title}
                      className="w-full max-h-48 object-contain rounded-xl bg-slate-100 border border-slate-200"
                    />
                  )}
                  <div className="space-y-1.5 text-xs text-slate-600 pt-1">
                    <div className="flex justify-between">
                      <span className="text-slate-500">Category</span>
                      <span className="font-medium text-navy">{selected.category}</span>
                    </div>
                    <div className="flex justify-between items-center">
                      <span className="text-slate-500">Priority</span>
                      <PriorityBadge priority={selected.priority} />
                    </div>
                    <SlaBadge complaint={selected} compact />
                    <div className="flex justify-between">
                      <span className="text-slate-500">Department</span>
                      <span className="font-medium text-navy">
                        {selected.department_name || 'Pending'}
                      </span>
                    </div>
                    {selected.assigned_officer_name && (
                      <div className="flex justify-between">
                        <span className="text-slate-500">Assigned Officer</span>
                        <span className="font-medium text-navy">{selected.assigned_officer_name}</span>
                      </div>
                    )}
                    <div className="flex justify-between">
                      <span className="text-slate-500">Reported</span>
                      <span className="font-medium text-navy">{formatDate(selected.created_at)}</span>
                    </div>
                    <div className="flex justify-between items-center pt-1">
                      <span className="text-slate-500 flex items-center gap-1">
                        <ShieldCheck className="w-3.5 h-3.5 text-civic-purple" />
                        AI Verification
                      </span>
                      <span className="font-semibold text-navy">
                        {selected.is_verified ? 'Verified' : 'In Review'}
                        {selected.confidence_score != null
                          ? ` (${Math.round(selected.confidence_score * 100)}%)`
                          : ''}
                      </span>
                    </div>
                  </div>
                  <Link
                    to={`/complaints/${selected.tracking_code}`}
                    className="block w-full text-center py-2.5 rounded-xl text-xs font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
                  >
                    Open Full Complaint Record
                  </Link>
                </div>
              ) : (
                <p className="text-sm text-slate-500 leading-relaxed">
                  Click any marker or cluster on the map to inspect real stored grievance details,
                  assigned officer, category, priority, and evidence photographs.
                </p>
              )}
            </div>
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
