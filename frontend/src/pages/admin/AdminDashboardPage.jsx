import { useCallback, useEffect, useMemo, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  Ban,
  BarChart3,
  Building2,
  CheckCircle2,
  Clock,
  CopyCheck,
  Download,
  FileText,
  Flame,
  Globe2,
  HardDrive,
  LayoutDashboard,
  ListChecks,
  MapPin,
  MessageSquare,
  Plus,
  RefreshCw,
  Search,
  Settings,
  ShieldCheck,
  ShieldAlert,
  Star,
  Tag,
  TrendingUp,
  UserCheck,
  Users,
  Zap,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { StatCard } from '../../components/common/StatCard';
import { AuthImage } from '../../components/common/AuthImage';
import { SlaBadge } from '../../components/common/SlaBadge';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../../components/common/States';
import {
  CategoryDoughnutChart,
  ComplaintsTrendChart,
  DepartmentBarChart,
} from '../../components/charts/AnalyticsCharts';
import { CivicMap } from '../../components/maps/CivicMap';
import {
  AssignDepartmentModal,
  PriorityOverrideModal,
  StatusUpdateModal,
} from '../../components/complaints/ActionModals';
import { StaffManagementSection } from '../../components/admin/StaffManagementSection';
import {
  AuditLogsSection,
  CategoriesSection,
  CitizensSection,
  DuplicatesSection,
  EscalationsSection,
  HotspotsSection,
  OfficerPerformanceSection,
  SettingsSection,
  StorageSection,
} from '../../components/admin/AdminPlatformSections';
import {
  AdminFeedbackSection,
  AiApproveButton,
  IntelligentQueueSection,
  RegionChangeRequestsSection,
  RegionalSettingsSection,
} from '../../components/admin/AdminRegionSections';
import { useAuth } from '../../context/AuthContext';
import { platformService } from '../../services/platformService';
import { analyticsService } from '../../services/analyticsService';
import { complaintService } from '../../services/complaintService';
import { departmentService } from '../../services/departmentService';
import { adminService } from '../../services/adminService';
import { staffService } from '../../services/staffService';
import { aiService } from '../../services/aiService';
import { mapService } from '../../services/mapService';
import { useToast } from '../../context/ToastContext';
import { CIVIC_CATEGORIES, COMPLAINT_STATUSES, PRIORITY_OPTIONS } from '../../utils/constants';
import { exportComplaintsToCsv, extractErrorMessage, formatDate } from '../../utils/formatters';

export function AdminDashboardPage() {
  const { authorizedRegions, activeRegionId, activeRegion, setActiveRegion, isSuperAdmin } = useAuth();
  const toast = useToast();
  const [activeTab, setActiveTab] = useState('overview');
  const [dashboard, setDashboard] = useState(null);
  const [complaints, setComplaints] = useState([]);
  const [departments, setDepartments] = useState([]);
  const [staffList, setStaffList] = useState([]);
  const [geojson, setGeojson] = useState({ type: 'FeatureCollection', features: [] });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const [filters, setFilters] = useState({ search: '', status: '', category: '', priority: '' });
  const [assignTarget, setAssignTarget] = useState(null);
  const [statusTarget, setStatusTarget] = useState(null);
  const [priorityTarget, setPriorityTarget] = useState(null);
  const [actionBusy, setActionBusy] = useState(false);

  const [deptForm, setDeptForm] = useState({
    name: '',
    description: '',
    contact_email: '',
    contact_phone: '',
  });
  const [creatingDept, setCreatingDept] = useState(false);

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const regionParams = activeRegionId ? { municipality_id: activeRegionId } : {};
      const [dashRes, listRes, deptRes, staffRes, mapRes] = await Promise.all([
        analyticsService.getAdminDashboard(regionParams),
        complaintService.list({ per_page: 100, ...regionParams }),
        departmentService.list(true, regionParams),
        staffService.list(regionParams),
        mapService.getGeoJson(regionParams),
      ]);
      setDashboard(dashRes);
      setComplaints(listRes.complaints || []);
      setDepartments(deptRes || []);
      setStaffList(staffRes.staff || []);
      setGeojson(mapRes);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeRegionId]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const filteredComplaints = useMemo(() => {
    return complaints.filter((c) => {
      if (filters.status && c.status !== filters.status) return false;
      if (filters.category && c.category !== filters.category) return false;
      if (filters.priority && c.priority !== filters.priority) return false;
      if (filters.search.trim()) {
        const q = filters.search.trim().toLowerCase();
        const hay = `${c.tracking_code} ${c.title} ${c.address_label || ''} ${c.citizen_name || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [complaints, filters]);

  const humanReviewQueue = useMemo(
    () =>
      complaints.filter(
        (c) =>
          c.status === 'pending_review' ||
          c.ai_verification?.is_duplicate ||
          (c.ai_verification && !c.ai_verification.is_verified)
      ),
    [complaints]
  );

  const aiQueue = useMemo(
    () => complaints.filter((c) => c.ai_verification != null),
    [complaints]
  );

  const handleAssignSubmit = async (payload) => {
    if (!assignTarget) return;
    setActionBusy(true);
    try {
      await adminService.assignDepartment(assignTarget.id, payload);
      toast.success(`Assigned ${assignTarget.tracking_code} successfully.`);
      setAssignTarget(null);
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleStatusSubmit = async (payload, resolutionFiles = []) => {
    if (!statusTarget) return;
    setActionBusy(true);
    try {
      await adminService.updateStatus(statusTarget.id, payload, resolutionFiles);
      toast.success(`Updated status for ${statusTarget.tracking_code}.`);
      setStatusTarget(null);
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handlePriorityOverride = async (payload) => {
    if (!priorityTarget) return;
    setActionBusy(true);
    try {
      await complaintService.overridePriority(priorityTarget.id, payload);
      toast.success(`Priority overridden for ${priorityTarget.tracking_code}.`);
      setPriorityTarget(null);
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setActionBusy(false);
    }
  };

  const handleDownloadSummaryReport = async () => {
    try {
      const report = await platformService.getSummaryReport();
      const blob = new Blob([JSON.stringify(report, null, 2)], { type: 'application/json' });
      const url = URL.createObjectURL(blob);
      const a = document.createElement('a');
      a.href = url;
      a.download = `civicfix-kuppam-summary-${new Date().toISOString().slice(0, 10)}.json`;
      a.click();
      URL.revokeObjectURL(url);
      toast.success('Summary report downloaded.');
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleReverify = async (complaint) => {
    try {
      await aiService.reverify(complaint.id);
      toast.success(`AI re-verification completed for ${complaint.tracking_code}.`);
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  const handleCreateDepartment = async (e) => {
    e.preventDefault();
    if (deptForm.name.trim().length < 2) return;
    setCreatingDept(true);
    try {
      await departmentService.create({
        name: deptForm.name.trim(),
        description: deptForm.description.trim() || null,
        contact_email: deptForm.contact_email.trim() || null,
        contact_phone: deptForm.contact_phone.trim() || null,
      });
      toast.success(`Department "${deptForm.name.trim()}" created.`);
      setDeptForm({ name: '', description: '', contact_email: '', contact_phone: '' });
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setCreatingDept(false);
    }
  };

  const navItems = [
    { label: 'Overview', icon: LayoutDashboard, active: activeTab === 'overview', onClick: () => setActiveTab('overview') },
    { label: 'Complaint Queue', icon: Zap, active: activeTab === 'queue', onClick: () => setActiveTab('queue'), badge: complaints.filter((c) => !['resolved', 'rejected', 'withdrawn'].includes(c.status)).length },
    { label: 'Manage Complaints', icon: ListChecks, active: activeTab === 'complaints', onClick: () => setActiveTab('complaints'), badge: complaints.length },
    { label: 'Authorized Map', to: '/map', icon: MapPin },
    { label: 'AI Verification', icon: ShieldCheck, active: activeTab === 'ai', onClick: () => setActiveTab('ai'), badge: aiQueue.length },
    { label: 'Human Review', icon: AlertTriangle, active: activeTab === 'review', onClick: () => setActiveTab('review'), badge: humanReviewQueue.length },
    { label: 'SLA Escalations', icon: ShieldAlert, active: activeTab === 'escalations', onClick: () => setActiveTab('escalations'), badge: dashboard?.kpis?.overdue_complaints || undefined },
    { label: 'Duplicate Review', icon: CopyCheck, active: activeTab === 'duplicates', onClick: () => setActiveTab('duplicates') },
    { label: 'Feedback', icon: MessageSquare, active: activeTab === 'feedback', onClick: () => setActiveTab('feedback') },
    { label: 'Region Changes', icon: Globe2, active: activeTab === 'region-changes', onClick: () => setActiveTab('region-changes') },
    { label: 'Hotspots', icon: Flame, active: activeTab === 'hotspots', onClick: () => setActiveTab('hotspots') },
    { label: 'Citizens', icon: UserCheck, active: activeTab === 'citizens', onClick: () => setActiveTab('citizens') },
    { label: 'Staff Management', icon: Users, active: activeTab === 'staff', onClick: () => setActiveTab('staff'), badge: staffList.length },
    { label: 'Officer Stats', icon: TrendingUp, active: activeTab === 'performance', onClick: () => setActiveTab('performance') },
    { label: 'Departments', icon: Building2, active: activeTab === 'departments', onClick: () => setActiveTab('departments') },
    { label: 'Categories', icon: Tag, active: activeTab === 'categories', onClick: () => setActiveTab('categories') },
    { label: 'Analytics & Map', icon: BarChart3, active: activeTab === 'analytics', onClick: () => setActiveTab('analytics') },
    { label: 'Regional SLA', icon: Settings, active: activeTab === 'regional-settings', onClick: () => setActiveTab('regional-settings') },
    ...(isSuperAdmin
      ? [
          { label: 'Super Admin', to: '/super-admin', icon: Globe2 },
          { label: 'Storage', icon: HardDrive, active: activeTab === 'storage', onClick: () => setActiveTab('storage') },
          { label: 'Settings', icon: Settings, active: activeTab === 'settings', onClick: () => setActiveTab('settings') },
        ]
      : []),
    { label: 'Audit Logs', icon: FileText, active: activeTab === 'audit', onClick: () => setActiveTab('audit') },
  ];

  const kpis = dashboard?.kpis || {
    total_complaints: 0,
    pending_complaints: 0,
    in_progress_complaints: 0,
    resolved_complaints: 0,
    withdrawn_complaints: 0,
    critical_complaints: 0,
    resolution_rate: 0,
    avg_resolution_hours: 0,
    avg_citizen_rating: 0,
    feedback_count: 0,
  };
  const aiMetrics = dashboard?.ai_metrics || {
    total_runs: 0,
    verified_runs: 0,
    duplicate_flags: 0,
    avg_confidence_percent: 0,
  };

  const renderComplaintsTable = (rows, showReason = false) =>
    rows.length === 0 ? (
      <EmptyState
        icon={FileText}
        title="No complaints in this queue"
        description="Everything is up to date."
      />
    ) : (
      <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
        <table className="w-full text-sm text-left">
          <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
            <tr>
              <th className="px-4 py-3">Tracking</th>
              <th className="px-4 py-3">Complaint</th>
              <th className="px-4 py-3">Department</th>
              <th className="px-4 py-3">Priority</th>
              <th className="px-4 py-3">Status</th>
              <th className="px-4 py-3">{showReason ? 'AI / Review Reason' : 'AI Score'}</th>
              <th className="px-4 py-3 text-right">Actions</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {rows.map((c) => (
              <tr key={c.id} className="hover:bg-slate-50/70">
                <td className="px-4 py-3 whitespace-nowrap">
                  <Link
                    to={`/complaints/${c.tracking_code}`}
                    className="font-mono font-bold text-xs text-civic-teal hover:underline"
                  >
                    #{c.tracking_code}
                  </Link>
                  <div className="text-[11px] text-slate-400">{formatDate(c.created_at)}</div>
                </td>
                <td className="px-4 py-3 min-w-[240px]">
                  <div className="flex items-center gap-2.5">
                    {c.image_url && (
                      <AuthImage
                        src={c.image_url}
                        alt={c.title}
                        className="w-10 h-10 rounded-lg object-cover border border-slate-200 shrink-0"
                      />
                    )}
                    <div className="min-w-0">
                      <div className="font-semibold text-navy leading-snug">{c.title}</div>
                      <div className="text-xs text-slate-500">{c.category}</div>
                    </div>
                  </div>
                </td>
                <td className="px-4 py-3 text-xs text-slate-700 whitespace-nowrap">
                  <div>{c.department_name || <span className="text-amber-600 font-medium">Unassigned</span>}</div>
                  {c.assigned_officer_name && (
                    <div className="text-[11px] text-slate-500">Officer: {c.assigned_officer_name}</div>
                  )}
                </td>
                <td className="px-4 py-3">
                  <div className="flex flex-col items-start gap-1">
                    <PriorityBadge priority={c.priority} />
                    <SlaBadge complaint={c} compact />
                  </div>
                </td>
                <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                <td className="px-4 py-3 text-xs">
                  {showReason ? (
                    <div className="max-w-[240px] space-y-0.5 text-slate-700">
                      <div className="font-semibold">
                        {c.ai_verification?.confidence_percent ?? '—'}% ·{' '}
                        {c.ai_verification?.is_duplicate ? 'Duplicate Flag' : 'Manual Check'}
                      </div>
                      <div className="text-[11px] text-slate-500">
                        {(c.ai_verification?.analysis_details?.summary_notes || []).join(' ') || 'Pending review'}
                      </div>
                    </div>
                  ) : c.ai_verification ? (
                    <div>
                      <span className="font-semibold text-navy">{c.ai_verification.confidence_percent}%</span>
                      <div className="text-[11px] text-slate-500">
                        {c.ai_verification.is_duplicate
                          ? 'Duplicate'
                          : c.ai_verification.is_verified
                            ? 'Verified'
                            : 'Review'}
                      </div>
                    </div>
                  ) : (
                    '—'
                  )}
                </td>
                <td className="px-4 py-3 text-right whitespace-nowrap">
                  <div className="inline-flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => setAssignTarget(c)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-teal-50 text-civic-teal border border-teal-200 hover:bg-teal-100"
                    >
                      Assign
                    </button>
                    <button
                      type="button"
                      onClick={() => setStatusTarget(c)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100"
                    >
                      Status
                    </button>
                    <button
                      type="button"
                      onClick={() => setPriorityTarget(c)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold bg-purple-50 text-civic-purple border border-purple-200 hover:bg-purple-100"
                    >
                      Priority
                    </button>
                    <AiApproveButton complaint={c} onApproved={loadAll} />
                    <button
                      type="button"
                      onClick={() => handleReverify(c)}
                      title="Re-run AI Verification"
                      className="p-1.5 rounded-lg text-civic-purple bg-purple-50 border border-purple-200 hover:bg-purple-100"
                    >
                      <RefreshCw className="w-3.5 h-3.5" />
                    </button>
                  </div>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    );

  return (
    <DashboardLayout
      title="Admin Control Center"
      subtitle={
        activeRegion?.name
          ? `${activeRegion.name} grievance management, AI verification, and analytics`
          : 'Municipal grievance management, AI verification, and analytics'
      }
      navItems={navItems}
      headerAction={
        <div className="flex items-center gap-2">
          {authorizedRegions.length > 0 && (
            <select
              value={activeRegionId}
              onChange={(e) => setActiveRegion(e.target.value)}
              aria-label="Select Authorized Region"
              className="rounded-xl border border-slate-300 bg-slate-50 px-2.5 py-1.5 text-xs font-semibold text-navy max-w-[180px]"
            >
              {authorizedRegions.map((r) => (
                <option key={r.municipality_id || r.id} value={r.municipality_id || r.id}>
                  {r.name}
                </option>
              ))}
            </select>
          )}
          <button
            type="button"
            onClick={handleDownloadSummaryReport}
            aria-label="Download summary report"
            className="hidden md:inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs sm:text-sm font-semibold border border-slate-300 bg-white text-navy hover:bg-slate-50"
          >
            <FileText className="w-4 h-4" />
            Report
          </button>
          <button
            type="button"
            onClick={() => exportComplaintsToCsv(filteredComplaints)}
            disabled={filteredComplaints.length === 0}
            aria-label="Export complaints to CSV"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs sm:text-sm font-semibold border border-slate-300 bg-white text-navy hover:bg-slate-50 disabled:opacity-50"
          >
            <Download className="w-4 h-4" />
            <span className="hidden sm:inline">Export CSV</span>
          </button>
          <button
            type="button"
            onClick={loadAll}
            aria-label="Refresh dashboard"
            className="inline-flex items-center gap-1.5 px-3 py-2 rounded-xl text-xs sm:text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
          >
            <RefreshCw className="w-4 h-4" />
            <span className="hidden sm:inline">Refresh</span>
          </button>
        </div>
      }
    >
      <div className="space-y-6">
        {error && <ErrorBanner message={error} onRetry={loadAll} />}
        {loading ? (
          <LoadingState message="Loading municipal dashboard..." />
        ) : (
          <>
            {activeTab === 'overview' && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 md:grid-cols-3 xl:grid-cols-4 gap-4">
                  <StatCard icon={FileText} label="Total Complaints" value={kpis.total_complaints} accent="blue" />
                  <StatCard icon={Clock} label="Pending / Active" value={kpis.pending_complaints} accent="amber" />
                  <StatCard icon={CheckCircle2} label="Resolved" value={kpis.resolved_complaints} subtitle={`Avg ${kpis.avg_resolution_hours} hrs`} accent="green" />
                  <StatCard icon={AlertTriangle} label="Overdue SLA" value={kpis.overdue_complaints ?? 0} accent="amber" />
                  <StatCard icon={Ban} label="Withdrawn" value={kpis.withdrawn_complaints} accent="blue" />
                  <StatCard icon={AlertTriangle} label="Critical / Urgent" value={kpis.critical_complaints} accent="purple" />
                  <StatCard
                    icon={TrendingUp}
                    label="Resolution Rate"
                    value={`${kpis.resolution_rate}%`}
                    subtitle={kpis.feedback_count ? `${kpis.avg_citizen_rating}/5 avg rating` : 'No ratings yet'}
                    accent="purple"
                  />
                </div>

                {/* AI metrics strip */}
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <div className="bg-navy text-white rounded-card p-4">
                    <div className="text-xs text-slate-400">AI Verification Runs</div>
                    <div className="font-heading text-2xl font-bold mt-0.5">{aiMetrics.total_runs}</div>
                  </div>
                  <div className="bg-navy text-white rounded-card p-4">
                    <div className="text-xs text-slate-400">Verified Runs</div>
                    <div className="font-heading text-2xl font-bold text-emerald-400 mt-0.5">{aiMetrics.verified_runs}</div>
                  </div>
                  <div className="bg-navy text-white rounded-card p-4">
                    <div className="text-xs text-slate-400">Duplicate Flags</div>
                    <div className="font-heading text-2xl font-bold text-amber-300 mt-0.5">{aiMetrics.duplicate_flags}</div>
                  </div>
                  <div className="bg-navy text-white rounded-card p-4">
                    <div className="text-xs text-slate-400">Citizen Rating</div>
                    <div className="font-heading text-2xl font-bold text-civic-cyan mt-0.5 inline-flex items-center gap-1.5">
                      <Star className="w-5 h-5" />
                      {kpis.feedback_count ? `${kpis.avg_citizen_rating}/5` : '—'}
                    </div>
                  </div>
                </div>

                {/* Charts */}
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  <div className="lg:col-span-7 bg-white rounded-card border border-civic-border shadow-card p-5 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy mb-3">Complaints Trend (6 Months)</h3>
                    <ComplaintsTrendChart trends={dashboard?.trends} />
                  </div>
                  <div className="lg:col-span-5 bg-white rounded-card border border-civic-border shadow-card p-5 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy mb-3">Top Categories</h3>
                    <CategoryDoughnutChart categories={dashboard?.categories} />
                  </div>
                </div>

                {/* Map preview */}
                <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
                  <div className="flex items-center justify-between">
                    <h3 className="font-heading font-semibold text-navy">Live Grievance Locations (Authorized View)</h3>
                    <Link to="/map" className="text-xs font-semibold text-civic-teal hover:underline">
                      Open Full Authorized Map →
                    </Link>
                  </div>
                  <CivicMap geojson={geojson} height="340px" enableClustering showHeatmap />
                </div>
              </div>
            )}

            {activeTab === 'complaints' && (
              <div className="space-y-4">
                <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap gap-3">
                  <div className="relative flex-1 min-w-[200px]">
                    <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
                    <input
                      type="text"
                      value={filters.search}
                      onChange={(e) => setFilters({ ...filters, search: e.target.value })}
                      placeholder="Search code, title, ward, citizen..."
                      className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                    />
                  </div>
                  <select
                    value={filters.category}
                    onChange={(e) => setFilters({ ...filters, category: e.target.value })}
                    className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">All Categories</option>
                    {CIVIC_CATEGORIES.map((c) => <option key={c} value={c}>{c}</option>)}
                  </select>
                  <select
                    value={filters.status}
                    onChange={(e) => setFilters({ ...filters, status: e.target.value })}
                    className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
                  >
                    <option value="">All Statuses</option>
                    {COMPLAINT_STATUSES.map((s) => <option key={s.value} value={s.value}>{s.label}</option>)}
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

                {renderComplaintsTable(filteredComplaints)}
              </div>
            )}

            {activeTab === 'ai' && (
              <div className="space-y-4">
                <div className="bg-purple-50 border border-purple-200 rounded-card p-4 text-sm text-purple-900 flex items-start gap-3">
                  <ShieldCheck className="w-5 h-5 shrink-0 mt-0.5 text-civic-purple" />
                  <div>
                    <div className="font-semibold">AI Verification Queue ({aiQueue.length} analyzed complaints)</div>
                    <p className="text-xs mt-0.5">
                      Each row reflects the latest persisted <code>AIVerification</code> record. Click the refresh icon to append a fresh re-verification run.
                    </p>
                  </div>
                </div>
                {renderComplaintsTable(aiQueue, true)}
              </div>
            )}

            {activeTab === 'review' && (
              <div className="space-y-4">
                <div className="bg-amber-50 border border-amber-200 rounded-card p-4 text-sm text-amber-900 flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 shrink-0 mt-0.5 text-amber-600" />
                  <div>
                    <div className="font-semibold">Human-Review Queue ({humanReviewQueue.length} flagged)</div>
                    <p className="text-xs mt-0.5">
                      Contains complaints flagged as duplicates, low confidence, category mismatch, or awaiting manual verification.
                    </p>
                  </div>
                </div>
                {renderComplaintsTable(humanReviewQueue, true)}
              </div>
            )}

            {activeTab === 'duplicates' && (
              <DuplicatesSection onAssign={(c) => setAssignTarget(c)} />
            )}

            {activeTab === 'hotspots' && <HotspotsSection />}

            {activeTab === 'citizens' && <CitizensSection />}

            {activeTab === 'staff' && (
              <StaffManagementSection
                staffList={staffList}
                departments={departments}
                onRefresh={loadAll}
              />
            )}

            {activeTab === 'departments' && (
              <div className="space-y-6">
                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  <div className="lg:col-span-7 space-y-4">
                    <h3 className="font-heading text-lg font-bold text-navy flex items-center gap-2">
                      <Building2 className="w-5 h-5 text-civic-teal" />
                      Municipal Departments ({departments.length})
                    </h3>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                      {departments.map((d) => (
                        <div key={d.id} className="bg-white rounded-card border border-civic-border shadow-card p-4 space-y-2">
                          <div className="flex items-start justify-between gap-2">
                            <h4 className="font-heading font-semibold text-navy text-sm">{d.name}</h4>
                            <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${d.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>
                              {d.is_active ? 'Active' : 'Inactive'}
                            </span>
                          </div>
                          <p className="text-xs text-slate-500 line-clamp-2">{d.description || 'Municipal department'}</p>
                          <div className="pt-2 border-t border-slate-100 grid grid-cols-3 gap-2 text-xs text-center">
                            <div className="rounded-lg bg-slate-50 py-1.5">
                              <div className="font-bold text-navy">{d.active_complaints ?? 0}</div>
                              <div className="text-[10px] text-slate-500">Active</div>
                            </div>
                            <div className="rounded-lg bg-emerald-50 py-1.5">
                              <div className="font-bold text-emerald-700">{d.resolved_complaints ?? 0}</div>
                              <div className="text-[10px] text-emerald-700">Resolved</div>
                            </div>
                            <div className="rounded-lg bg-teal-50 py-1.5">
                              <div className="font-bold text-civic-teal">{d.staff_count ?? 0}</div>
                              <div className="text-[10px] text-civic-teal">Staff</div>
                            </div>
                          </div>
                          {d.contact_email && (
                            <div className="text-[11px] text-slate-400 truncate">{d.contact_email}</div>
                          )}
                        </div>
                      ))}
                    </div>
                  </div>

                  <div className="lg:col-span-5 space-y-6">
                    <form
                      onSubmit={handleCreateDepartment}
                      className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3"
                    >
                      <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
                        <Plus className="w-4 h-4 text-civic-teal" />
                        Add New Department
                      </h3>
                      <input
                        type="text"
                        required
                        value={deptForm.name}
                        onChange={(e) => setDeptForm({ ...deptForm, name: e.target.value })}
                        placeholder="Department name"
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                      />
                      <textarea
                        rows={2}
                        value={deptForm.description}
                        onChange={(e) => setDeptForm({ ...deptForm, description: e.target.value })}
                        placeholder="Responsibilities..."
                        className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                      />
                      <div className="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <input
                          type="email"
                          value={deptForm.contact_email}
                          onChange={(e) => setDeptForm({ ...deptForm, contact_email: e.target.value })}
                          placeholder="Contact email"
                          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                        <input
                          type="tel"
                          value={deptForm.contact_phone}
                          onChange={(e) => setDeptForm({ ...deptForm, contact_phone: e.target.value })}
                          placeholder="Contact phone"
                          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
                        />
                      </div>
                      <button
                        type="submit"
                        disabled={creatingDept}
                        className="w-full py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60"
                      >
                        {creatingDept ? 'Creating...' : 'Create Department'}
                      </button>
                    </form>

                    <div className="bg-teal-50 border border-teal-200 rounded-card p-5 space-y-2 text-sm text-navy">
                      <div className="flex items-center gap-2 font-heading font-semibold text-civic-teal">
                        <Users className="w-4 h-4" />
                        Manage Staff Assignments
                      </div>
                      <p className="text-xs leading-relaxed text-slate-700">
                        Provision new municipal officers, edit designations, reset temporary passwords, or reassign staff across departments in the Staff Management tab.
                      </p>
                      <button
                        type="button"
                        onClick={() => setActiveTab('staff')}
                        className="mt-1 inline-flex items-center gap-1.5 px-3.5 py-2 rounded-lg text-xs font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
                      >
                        Open Staff Management ({staffList.length})
                      </button>
                    </div>
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'categories' && (
              <CategoriesSection departments={departments} onUpdated={loadAll} />
            )}

            {activeTab === 'analytics' && (
              <div className="space-y-6">
                <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
                  <div className="bg-white rounded-card border border-civic-border shadow-card p-5 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy mb-3">Monthly Filing vs Resolution</h3>
                    <ComplaintsTrendChart trends={dashboard?.trends} />
                  </div>
                  <div className="bg-white rounded-card border border-civic-border shadow-card p-5 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy mb-3">Department Workload</h3>
                    <DepartmentBarChart departments={dashboard?.departments} />
                  </div>
                </div>

                <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                  <div className="lg:col-span-5 bg-white rounded-card border border-civic-border shadow-card p-5 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy mb-3">Category Share</h3>
                    <CategoryDoughnutChart categories={dashboard?.categories} />
                  </div>
                  <div className="lg:col-span-7 bg-white rounded-card border border-civic-border shadow-card p-5 space-y-4 min-w-0 overflow-hidden">
                    <h3 className="font-heading font-semibold text-navy flex items-center gap-2">
                      <UserCheck className="w-5 h-5 text-civic-teal" />
                      Priority Distribution
                    </h3>
                    <div className="grid grid-cols-2 sm:grid-cols-5 gap-3">
                      {Object.entries(dashboard?.priorities || {}).map(([key, count]) => (
                        <div key={key} className="rounded-xl bg-civic-bg border border-civic-border p-3 text-center">
                          <div className="font-heading text-xl font-bold text-navy">{count}</div>
                          <div className="text-xs capitalize text-slate-500">{key}</div>
                        </div>
                      ))}
                    </div>
                    <CivicMap geojson={geojson} height="240px" enableClustering showHeatmap />
                  </div>
                </div>
              </div>
            )}

            {activeTab === 'escalations' && <EscalationsSection />}

            {activeTab === 'queue' && (
              <IntelligentQueueSection activeRegionId={activeRegionId} onChanged={loadAll} />
            )}

            {activeTab === 'feedback' && (
              <AdminFeedbackSection activeRegionId={activeRegionId} />
            )}

            {activeTab === 'region-changes' && (
              <RegionChangeRequestsSection activeRegionId={activeRegionId} />
            )}

            {activeTab === 'regional-settings' && (
              <RegionalSettingsSection activeRegionId={activeRegionId} />
            )}

            {activeTab === 'performance' && <OfficerPerformanceSection />}

            {activeTab === 'audit' && <AuditLogsSection />}

            {activeTab === 'storage' && <StorageSection />}

            {activeTab === 'settings' && <SettingsSection />}
          </>
        )}
      </div>

      <AssignDepartmentModal
        complaint={assignTarget}
        departments={departments}
        staffList={staffList}
        submitting={actionBusy}
        onClose={() => setAssignTarget(null)}
        onSubmit={handleAssignSubmit}
      />

      <StatusUpdateModal
        complaint={statusTarget}
        submitting={actionBusy}
        onClose={() => setStatusTarget(null)}
        onSubmit={handleStatusSubmit}
      />

      <PriorityOverrideModal
        complaint={priorityTarget}
        submitting={actionBusy}
        onClose={() => setPriorityTarget(null)}
        onConfirm={handlePriorityOverride}
      />
    </DashboardLayout>
  );
}
