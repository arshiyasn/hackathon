import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CheckCircle2,
  ClipboardList,
  Clock,
  LayoutDashboard,
  MapPin,
  RefreshCw,
  Search,
  ShieldCheck,
  Star,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { StatCard } from '../../components/common/StatCard';
import { AuthImage } from '../../components/common/AuthImage';
import { SlaBadge } from '../../components/common/SlaBadge';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../../components/common/States';
import { CivicMap } from '../../components/maps/CivicMap';
import { StatusUpdateModal } from '../../components/complaints/ActionModals';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { complaintService } from '../../services/complaintService';
import { regionService } from '../../services/regionService';
import { adminService } from '../../services/adminService';
import { aiService } from '../../services/aiService';
import { CIVIC_CATEGORIES, PRIORITY_OPTIONS } from '../../utils/constants';
import { extractErrorMessage, formatDateTime } from '../../utils/formatters';

export function OfficerDashboardPage() {
  const { user } = useAuth();
  const toast = useToast();

  const [complaints, setComplaints] = useState([]);
  const [selected, setSelected] = useState(null);
  const [statusTarget, setStatusTarget] = useState(null);
  const [submitting, setSubmitting] = useState(false);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [filters, setFilters] = useState({ search: '', category: '', priority: '', location: '' });

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await complaintService.list({ per_page: 100 });
      const items = res.complaints || [];
      setComplaints(items);
      setSelected((prev) => {
        if (!prev) return items[0] || null;
        return items.find((i) => i.id === prev.id) || items[0] || null;
      });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  const filteredComplaints = useMemo(() => {
    return complaints.filter((c) => {
      if (filters.category && c.category !== filters.category) return false;
      if (filters.priority && c.priority !== filters.priority) return false;
      if (filters.location.trim()) {
        const loc = filters.location.trim().toLowerCase();
        const area = `${c.ward || ''} ${c.address_label || ''}`.toLowerCase();
        if (!area.includes(loc)) return false;
      }
      if (filters.search.trim()) {
        const q = filters.search.trim().toLowerCase();
        const hay = `${c.tracking_code} ${c.title} ${c.description || ''} ${c.address_label || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [complaints, filters]);

  const handleStatusUpdate = async (payload, resolutionFiles = []) => {
    if (!statusTarget) return;
    setSubmitting(true);
    try {
      await adminService.updateStatus(statusTarget.id, payload, resolutionFiles);
      toast.success(`Status updated for ${statusTarget.tracking_code}.`);
      setStatusTarget(null);
      await loadComplaints();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  const handleReverify = async (complaint) => {
    try {
      await aiService.reverify(complaint.id);
      toast.success(`AI verification refreshed for ${complaint.tracking_code}.`);
      await loadComplaints();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const navItems = [
    { label: 'Assigned Work Queue', to: '/officer', icon: LayoutDashboard, end: true },
    { label: 'Authorized Map', to: '/map', icon: MapPin },
  ];

  const resolvedCount = complaints.filter((c) => c.status === 'resolved').length;
  const activeCount = complaints.filter(
    (c) => !['resolved', 'rejected', 'withdrawn'].includes(c.status)
  ).length;
  const overdueCount = complaints.filter((c) => c.is_overdue).length;
  const urgentCount = complaints.filter(
    (c) =>
      ['critical', 'urgent', 'high'].includes(c.priority) &&
      !['resolved', 'rejected', 'withdrawn'].includes(c.status)
  ).length;

  const evidencePhotos = selected?.images?.length
    ? selected.images.map((img) => ({ id: img.id, url: img.url || img.image_url, label: img.original_filename || selected.title }))
    : selected?.image_url
      ? [{ id: 'legacy-ev', url: selected.image_url, label: selected.title }]
      : [];

  const resolutionPhotos = selected?.resolution_images?.length
    ? selected.resolution_images.map((img) => ({ id: img.id, url: img.url || img.image_url, label: img.original_filename || 'Resolution proof' }))
    : selected?.resolution_image_url
      ? [{ id: 'legacy-res', url: selected.resolution_image_url, label: 'Resolution proof' }]
      : [];

  return (
    <DashboardLayout
      title="Officer Work Dashboard"
      subtitle={
        [user?.designation, user?.department_name]
          .filter(Boolean)
          .join(' · ') || 'Assigned Complaints & Field Resolution'
      }
      navItems={navItems}
      headerAction={
        <div className="flex items-center gap-2">
          <Link
            to="/map"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs sm:text-sm font-semibold border border-slate-300 bg-white text-navy hover:bg-slate-50"
          >
            <MapPin className="w-4 h-4 text-civic-teal" />
            <span className="hidden sm:inline">Open Map</span>
          </Link>
          <button
            type="button"
            onClick={loadComplaints}
            className="inline-flex items-center gap-1.5 px-3 sm:px-4 py-2 rounded-xl text-xs sm:text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
          >
            <RefreshCw className="w-4 h-4" />
            Refresh
          </button>
        </div>
      }
    >
      <div className="space-y-6">
        {error && <ErrorBanner message={error} onRetry={loadComplaints} />}

        <div className="grid grid-cols-2 lg:grid-cols-5 gap-4">
          <StatCard icon={ClipboardList} label="Total Assigned" value={complaints.length} accent="blue" />
          <StatCard icon={Clock} label="Pending Field Action" value={activeCount} accent="amber" />
          <StatCard icon={AlertTriangle} label="High / Urgent" value={urgentCount} accent="purple" />
          <StatCard icon={AlertTriangle} label="Overdue SLA" value={overdueCount} accent="amber" />
          <StatCard icon={CheckCircle2} label="Resolved" value={resolvedCount} accent="green" />
        </div>

        {/* Filters */}
        <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[180px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value })}
              placeholder="Search tracking code or title..."
              className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>
          <input
            type="text"
            value={filters.location}
            onChange={(e) => setFilters({ ...filters, location: e.target.value })}
            placeholder="Filter by ward / location..."
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm min-w-[170px]"
          />
          <select
            value={filters.category}
            onChange={(e) => setFilters({ ...filters, category: e.target.value })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">All Categories</option>
            {CIVIC_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
          </select>
          <select
            value={filters.priority}
            onChange={(e) => setFilters({ ...filters, priority: e.target.value })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
          >
            <option value="">All Priorities</option>
            {PRIORITY_OPTIONS.map((p) => <option key={p.value} value={p.value}>{p.label}</option>)}
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading assigned complaints..." />
        ) : filteredComplaints.length === 0 ? (
          <EmptyState
            icon={ClipboardList}
            title="No matching complaints"
            description="Adjust filters or check back when new complaints are assigned to your department."
          />
        ) : (
          <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
            {/* Queue list */}
            <div className="lg:col-span-5 space-y-3">
              {filteredComplaints.map((c) => {
                const isSelected = selected?.id === c.id;
                return (
                  <button
                    key={c.id}
                    type="button"
                    onClick={() => setSelected(c)}
                    className={`w-full text-left bg-white rounded-card border p-4 transition-all ${
                      isSelected
                        ? 'border-civic-teal ring-2 ring-teal-100 shadow-elevated'
                        : 'border-civic-border shadow-card hover:border-slate-300'
                    }`}
                  >
                    <div className="flex items-center justify-between gap-2 mb-1">
                      <span className="font-mono text-xs font-bold text-civic-teal">#{c.tracking_code}</span>
                      <StatusBadge status={c.status} />
                    </div>
                    <div className="font-heading font-semibold text-navy text-sm">{c.title}</div>
                    <div className="flex items-center justify-between gap-2 mt-2">
                      <span className="text-xs text-slate-500 truncate">
                        {c.ward ? `${c.ward} · ` : ''}{c.address_label || c.category}
                      </span>
                      <div className="flex items-center gap-1.5 shrink-0">
                        <SlaBadge complaint={c} compact />
                        <PriorityBadge priority={c.priority} />
                      </div>
                    </div>
                    {c.assigned_officer_name && (
                      <div className="text-[11px] text-civic-teal font-medium mt-1">
                        Assigned to: {c.assigned_officer_name}
                      </div>
                    )}
                  </button>
                );
              })}
            </div>

            {/* Selected detail */}
            <div className="lg:col-span-7">
              {selected && (
                <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5 sticky top-20">
                  <div className="flex flex-wrap items-start justify-between gap-3 border-b border-slate-100 pb-4">
                    <div>
                      <div className="flex items-center gap-2">
                        <span className="font-mono font-bold text-sm text-civic-teal">
                          #{selected.tracking_code}
                        </span>
                        <PriorityBadge priority={selected.priority} />
                      </div>
                      <h2 className="font-heading text-xl font-bold text-navy mt-1">{selected.title}</h2>
                      <p className="text-xs text-slate-500 mt-0.5">
                        Reported {formatDateTime(selected.created_at)} · {selected.category}
                      </p>
                    </div>
                    <div className="flex items-center gap-2">
                      <SlaBadge complaint={selected} />
                      <StatusBadge status={selected.status} />
                    </div>
                  </div>

                  <p className="text-sm text-slate-700 leading-relaxed">{selected.description}</p>

                  {/* Priority & SLA Deadline Summary */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-2.5 rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs">
                    <div>
                      <div className="text-slate-500">Assigned Date</div>
                      <div className="font-semibold text-navy">
                        {selected.assigned_at ? formatDateTime(selected.assigned_at) : formatDateTime(selected.created_at)}
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-500">Resolution Deadline</div>
                      <div className={`font-semibold ${selected.is_sla_breached ? 'text-red-700' : selected.is_approaching_breach ? 'text-orange-700' : 'text-navy'}`}>
                        {selected.sla_deadline_at ? formatDateTime(selected.sla_deadline_at) : '—'}
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-500">Acknowledgement</div>
                      <div className={`font-semibold ${selected.acknowledged_at ? 'text-emerald-700' : 'text-amber-700'}`}>
                        {selected.acknowledged_at ? formatDateTime(selected.acknowledged_at) : 'Pending Ack'}
                      </div>
                    </div>
                    <div>
                      <div className="text-slate-500">Priority</div>
                      <div className="mt-0.5"><PriorityBadge priority={selected.priority} /></div>
                    </div>
                  </div>

                  {selected.status === 'withdrawn' && selected.withdrawal_reason && (
                    <div className="rounded-xl bg-slate-100 border border-slate-300 p-3.5 text-sm text-slate-800">
                      <div className="text-xs font-semibold uppercase text-slate-600 mb-1">
                        Withdrawn by Citizen
                      </div>
                      <p>{selected.withdrawal_reason}</p>
                      {selected.withdrawn_at && (
                        <div className="text-[11px] text-slate-500 mt-1">
                          {formatDateTime(selected.withdrawn_at)}
                        </div>
                      )}
                    </div>
                  )}

                  {evidencePhotos.length > 0 && (
                    <div className="space-y-1.5">
                      <div className="text-xs font-semibold uppercase text-slate-500">
                        Citizen Evidence Photos ({evidencePhotos.length})
                      </div>
                      <div className={`grid gap-2 ${evidencePhotos.length > 1 ? 'grid-cols-2' : 'grid-cols-1'}`}>
                        {evidencePhotos.map((p) => (
                          <div key={p.id} className="rounded-xl bg-slate-100 border border-slate-200 p-2">
                            <AuthImage
                              src={p.url}
                              alt={p.label}
                              className="w-full max-h-56 object-contain rounded-lg"
                            />
                          </div>
                        ))}
                      </div>
                    </div>
                  )}

                  {(selected.inspection_notes || selected.resolution_notes || resolutionPhotos.length > 0) && (
                    <div className="space-y-3">
                      {selected.inspection_notes && (
                        <div className="rounded-xl bg-blue-50 border border-blue-200 p-3.5 text-sm text-blue-950">
                          <div className="text-xs font-semibold uppercase text-blue-700 mb-1">Inspection Notes</div>
                          <p>{selected.inspection_notes}</p>
                        </div>
                      )}
                      {selected.resolution_notes && (
                        <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3.5 text-sm text-emerald-950">
                          <div className="text-xs font-semibold uppercase text-emerald-700 mb-1">Resolution Notes</div>
                          <p>{selected.resolution_notes}</p>
                        </div>
                      )}
                      {resolutionPhotos.length > 0 && (
                        <div className="space-y-1.5">
                          <div className="text-xs font-semibold uppercase text-emerald-700">
                            Resolution Proof Photos ({resolutionPhotos.length})
                          </div>
                          <div className={`grid gap-2 ${resolutionPhotos.length > 1 ? 'grid-cols-2' : 'grid-cols-1'}`}>
                            {resolutionPhotos.map((p) => (
                              <div key={p.id} className="rounded-xl bg-emerald-50 border border-emerald-200 p-2">
                                <AuthImage
                                  src={p.url}
                                  alt={p.label}
                                  className="w-full max-h-52 object-contain rounded-lg"
                                />
                              </div>
                            ))}
                          </div>
                        </div>
                      )}
                    </div>
                  )}

                  {selected.feedback && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-3.5 text-sm text-amber-950">
                      <div className="flex items-center gap-2 text-xs font-semibold uppercase text-amber-700 mb-1">
                        <Star className="w-3.5 h-3.5 fill-amber-500 text-amber-500" />
                        Citizen Feedback · {selected.feedback.rating}/5
                      </div>
                      {selected.feedback.comment && <p className="text-xs">{selected.feedback.comment}</p>}
                    </div>
                  )}

                  <div className="rounded-xl bg-civic-bg border border-civic-border p-3.5 text-xs text-slate-600 flex flex-wrap items-center justify-between gap-2">
                    <span className="inline-flex items-center gap-1.5">
                      <MapPin className="w-4 h-4 text-civic-teal" />
                      {selected.address_label || `${selected.latitude}, ${selected.longitude}`}
                    </span>
                    <span className="font-mono">
                      {Number(selected.latitude).toFixed(5)}, {Number(selected.longitude).toFixed(5)}
                    </span>
                  </div>

                  <CivicMap
                    geojson={{
                      type: 'FeatureCollection',
                      features: [
                        {
                          type: 'Feature',
                          geometry: { type: 'Point', coordinates: [selected.longitude, selected.latitude] },
                          properties: {
                            id: selected.id,
                            tracking_code: selected.tracking_code,
                            title: selected.title,
                            category: selected.category,
                            status: selected.status,
                            priority: selected.priority,
                            address_label: selected.address_label,
                            department_name: selected.department_name,
                            assigned_officer_name: selected.assigned_officer_name,
                            image_url: selected.image_url,
                            created_at: selected.created_at,
                          },
                        },
                      ],
                    }}
                    height="220px"
                  />

                  <div className="flex flex-wrap gap-2 pt-2">
                    {!selected.acknowledged_at && !['resolved', 'rejected', 'withdrawn'].includes(selected.status) && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await regionService.acknowledgeComplaint(selected.tracking_code);
                            toast.success(`Acknowledged ${selected.tracking_code}.`);
                            await loadComplaints();
                          } catch (err) {
                            toast.error(extractErrorMessage(err));
                          }
                        }}
                        className="px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-navy hover:bg-navy-light"
                      >
                        Acknowledge Complaint
                      </button>
                    )}
                    {selected.acknowledged_at && selected.status !== 'in_progress' && !['resolved', 'rejected', 'withdrawn'].includes(selected.status) && (
                      <button
                        type="button"
                        onClick={async () => {
                          try {
                            await regionService.startWork(selected.tracking_code);
                            toast.success(`Started work on ${selected.tracking_code}.`);
                            await loadComplaints();
                          } catch (err) {
                            toast.error(extractErrorMessage(err));
                          }
                        }}
                        className="px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-blue-700 hover:bg-blue-800"
                      >
                        Start Work
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => setStatusTarget(selected)}
                      className="px-5 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
                    >
                      Update Progress / Resolve
                    </button>
                    {!['resolved', 'rejected', 'withdrawn'].includes(selected.status) && (
                      <button
                        type="button"
                        onClick={async () => {
                          const reason = window.prompt('Reason for requesting reassignment:');
                          if (!reason || reason.trim().length < 5) return;
                          try {
                            await regionService.requestReassignment(selected.tracking_code, reason.trim());
                            toast.success('Reassignment request sent.');
                            await loadComplaints();
                          } catch (err) {
                            toast.error(extractErrorMessage(err));
                          }
                        }}
                        className="px-4 py-2.5 rounded-xl text-sm font-semibold border border-amber-300 bg-amber-50 text-amber-800 hover:bg-amber-100"
                      >
                        Request Reassignment
                      </button>
                    )}
                    <button
                      type="button"
                      onClick={() => handleReverify(selected)}
                      className="inline-flex items-center gap-1.5 px-4 py-2.5 rounded-xl text-sm font-semibold bg-purple-50 text-civic-purple border border-purple-200 hover:bg-purple-100"
                    >
                      <ShieldCheck className="w-4 h-4" />
                      Re-run AI
                    </button>
                    <Link
                      to={`/complaints/${selected.tracking_code}`}
                      className="px-4 py-2.5 rounded-xl text-sm font-semibold border border-slate-300 text-navy hover:bg-slate-50"
                    >
                      Full Timeline
                    </Link>
                  </div>
                </div>
              )}
            </div>
          </div>
        )}
      </div>

      <StatusUpdateModal
        complaint={statusTarget}
        submitting={submitting}
        onClose={() => setStatusTarget(null)}
        onSubmit={handleStatusUpdate}
      />
    </DashboardLayout>
  );
}
