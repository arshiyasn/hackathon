import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  CopyCheck,
  Edit3,
  Flame,
  HardDrive,
  Loader2,
  MapPin,
  Plus,
  RefreshCw,
  Save,
  Search,
  Settings,
  Tag,
  Trash2,
  UserCheck,
  Users,
  UserX,
} from 'lucide-react';
import { AuthImage } from '../common/AuthImage';
import { PriorityBadge, StatusBadge } from '../common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../common/States';
import { platformService } from '../../services/platformService';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage, formatDate, formatDateTime } from '../../utils/formatters';

function formatBytes(bytes = 0) {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return `${bytes} B`;
  if (bytes < 1024 * 1024) return `${(bytes / 1024).toFixed(1)} KB`;
  return `${(bytes / (1024 * 1024)).toFixed(2)} MB`;
}

export function CitizensSection() {
  const toast = useToast();
  const [citizens, setCitizens] = useState([]);
  const [search, setSearch] = useState('');
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busyId, setBusyId] = useState(null);

  const load = useCallback(async (q = '') => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.listCitizens(q);
      setCitizens(res.citizens || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    const timer = setTimeout(() => load(search.trim()), 250);
    return () => clearTimeout(timer);
  }, [search, load]);

  const toggleStatus = async (citizen) => {
    setBusyId(citizen.id);
    try {
      const res = await platformService.setCitizenStatus(citizen.id, !citizen.is_active);
      toast.success(res.message || 'Citizen status updated.');
      await load(search.trim());
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div className="relative flex-1 min-w-[220px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search citizens by name, email, or phone..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
          />
        </div>
        <div className="text-xs font-semibold text-slate-500">
          {citizens.length} citizen account{citizens.length === 1 ? '' : 's'}
        </div>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => load(search.trim())} />}
      {loading ? (
        <LoadingState message="Loading citizen accounts..." />
      ) : citizens.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No citizens found"
          description="Registered citizen accounts will appear here."
        />
      ) : (
        <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Citizen</th>
                <th className="px-4 py-3">Contact</th>
                <th className="px-4 py-3 text-center">Total</th>
                <th className="px-4 py-3 text-center">Resolved</th>
                <th className="px-4 py-3 text-center">Withdrawn</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Joined</th>
                <th className="px-4 py-3 text-right">Action</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {citizens.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 font-semibold text-navy">{c.full_name}</td>
                  <td className="px-4 py-3 text-xs text-slate-600">
                    <div>{c.email}</div>
                    {c.phone && <div className="text-slate-400">{c.phone}</div>}
                  </td>
                  <td className="px-4 py-3 text-center font-semibold text-navy">{c.total_complaints ?? 0}</td>
                  <td className="px-4 py-3 text-center font-semibold text-emerald-700">{c.resolved_complaints ?? 0}</td>
                  <td className="px-4 py-3 text-center font-semibold text-slate-500">{c.withdrawn_complaints ?? 0}</td>
                  <td className="px-4 py-3">
                    <span className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${c.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-red-50 text-red-700'}`}>
                      {c.is_active ? 'Active' : 'Deactivated'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">{formatDate(c.created_at)}</td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    <button
                      type="button"
                      disabled={busyId === c.id}
                      onClick={() => toggleStatus(c)}
                      className={`inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold border transition-colors disabled:opacity-50 ${
                        c.is_active
                          ? 'bg-red-50 text-red-700 border-red-200 hover:bg-red-100'
                          : 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                      }`}
                    >
                      {c.is_active ? <UserX className="w-3.5 h-3.5" /> : <UserCheck className="w-3.5 h-3.5" />}
                      {c.is_active ? 'Deactivate' : 'Activate'}
                    </button>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function CategoriesSection({ departments = [], onUpdated }) {
  const toast = useToast();
  const [categories, setCategories] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [editingId, setEditingId] = useState(null);
  const [saving, setSaving] = useState(false);
  const [form, setForm] = useState({
    name: '',
    description: '',
    upload_guidelines: '',
    sla_hours: 48,
    default_department_id: '',
    is_active: true,
  });

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const items = await platformService.listAllCategories();
      setCategories(items);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const resetForm = () => {
    setEditingId(null);
    setForm({
      name: '',
      description: '',
      upload_guidelines: '',
      sla_hours: 48,
      default_department_id: '',
      is_active: true,
    });
  };

  const startEdit = (cat) => {
    setEditingId(cat.id);
    setForm({
      name: cat.name || '',
      description: cat.description || '',
      upload_guidelines: cat.upload_guidelines || '',
      sla_hours: cat.sla_hours || 48,
      default_department_id: cat.default_department_id || '',
      is_active: Boolean(cat.is_active),
    });
  };

  const handleSubmit = async (e) => {
    e.preventDefault();
    if (form.name.trim().length < 2) return;
    setSaving(true);
    try {
      const payload = {
        name: form.name.trim(),
        description: form.description.trim() || null,
        upload_guidelines: form.upload_guidelines.trim() || null,
        sla_hours: Number(form.sla_hours) || 48,
        default_department_id: form.default_department_id ? Number(form.default_department_id) : null,
        is_active: Boolean(form.is_active),
      };
      if (editingId) {
        await platformService.updateCategory(editingId, payload);
        toast.success('Category updated.');
      } else {
        await platformService.createCategory(payload);
        toast.success('Category created.');
      }
      resetForm();
      await load();
      onUpdated?.();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  const toggleActive = async (cat) => {
    try {
      await platformService.updateCategory(cat.id, { is_active: !cat.is_active });
      toast.success(`Category "${cat.name}" ${cat.is_active ? 'disabled' : 'enabled'}.`);
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  return (
    <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
      <div className="lg:col-span-7 space-y-4">
        <h3 className="font-heading text-lg font-bold text-navy flex items-center gap-2">
          <Tag className="w-5 h-5 text-civic-teal" />
          Complaint Categories ({categories.length})
        </h3>
        {error && <ErrorBanner message={error} onRetry={load} />}
        {loading ? (
          <LoadingState message="Loading categories..." />
        ) : categories.length === 0 ? (
          <EmptyState icon={Tag} title="No categories configured" description="Create your first category on the right." />
        ) : (
          <div className="space-y-3">
            {categories.map((cat) => (
              <div
                key={cat.id}
                className="bg-white rounded-card border border-civic-border shadow-card p-4 space-y-2"
              >
                <div className="flex flex-wrap items-start justify-between gap-2">
                  <div>
                    <div className="flex items-center gap-2">
                      <h4 className="font-heading font-semibold text-navy text-sm">{cat.name}</h4>
                      <span className={`text-[10px] font-semibold px-2 py-0.5 rounded-full ${cat.is_active ? 'bg-emerald-50 text-emerald-700' : 'bg-slate-100 text-slate-500'}`}>
                        {cat.is_active ? 'Active' : 'Inactive'}
                      </span>
                      <span className="text-[10px] font-semibold px-2 py-0.5 rounded-full bg-blue-50 text-blue-700">
                        SLA: {cat.sla_hours || 48}h
                      </span>
                    </div>
                    {cat.default_department_name && (
                      <div className="text-[11px] text-civic-teal font-medium mt-0.5">
                        Default Dept: {cat.default_department_name}
                      </div>
                    )}
                  </div>
                  <div className="flex items-center gap-1.5">
                    <button
                      type="button"
                      onClick={() => startEdit(cat)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg text-xs font-semibold border border-slate-200 text-navy hover:bg-slate-50"
                    >
                      <Edit3 className="w-3 h-3" /> Edit
                    </button>
                    <button
                      type="button"
                      onClick={() => toggleActive(cat)}
                      className="px-2.5 py-1 rounded-lg text-xs font-semibold border border-slate-200 text-slate-600 hover:bg-slate-50"
                    >
                      {cat.is_active ? 'Disable' : 'Enable'}
                    </button>
                  </div>
                </div>
                {cat.description && <p className="text-xs text-slate-600">{cat.description}</p>}
                {cat.upload_guidelines && (
                  <div className="text-[11px] bg-teal-50/70 border border-teal-100 rounded-lg px-2.5 py-1.5 text-teal-900">
                    <span className="font-semibold">Photo tip:</span> {cat.upload_guidelines}
                  </div>
                )}
              </div>
            ))}
          </div>
        )}
      </div>

      <div className="lg:col-span-5">
        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3 sticky top-20"
        >
          <div className="flex items-center justify-between">
            <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
              {editingId ? <Edit3 className="w-4 h-4 text-civic-teal" /> : <Plus className="w-4 h-4 text-civic-teal" />}
              {editingId ? 'Edit Category' : 'Add Category'}
            </h3>
            {editingId && (
              <button type="button" onClick={resetForm} className="text-xs text-slate-500 hover:text-navy">
                Cancel Edit
              </button>
            )}
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Category Name</label>
            <input
              type="text"
              required
              value={form.name}
              onChange={(e) => setForm({ ...form, name: e.target.value })}
              placeholder="e.g., Public Sanitation"
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Description</label>
            <textarea
              rows={2}
              value={form.description}
              onChange={(e) => setForm({ ...form, description: e.target.value })}
              placeholder="What civic issues belong in this category..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Photo Upload Guidelines</label>
            <textarea
              rows={2}
              value={form.upload_guidelines}
              onChange={(e) => setForm({ ...form, upload_guidelines: e.target.value })}
              placeholder="Guidance shown to citizens before uploading photos..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">SLA Resolution Deadline (Hours)</label>
            <input
              type="number"
              min="1"
              max="720"
              required
              value={form.sla_hours}
              onChange={(e) => setForm({ ...form, sla_hours: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Default Department</label>
            <select
              value={form.default_department_id}
              onChange={(e) => setForm({ ...form, default_department_id: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            >
              <option value="">None (manual routing)</option>
              {departments.map((d) => (
                <option key={d.id} value={d.id}>{d.name}</option>
              ))}
            </select>
          </div>

          <label className="flex items-center gap-2 text-xs text-navy font-medium cursor-pointer">
            <input
              type="checkbox"
              checked={form.is_active}
              onChange={(e) => setForm({ ...form, is_active: e.target.checked })}
              className="rounded border-slate-300 text-civic-teal focus:ring-civic-teal"
            />
            Active for new citizen complaints
          </label>

          <button
            type="submit"
            disabled={saving}
            className="w-full py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60 inline-flex items-center justify-center gap-1.5"
          >
            {saving && <Loader2 className="w-4 h-4 animate-spin" />}
            {editingId ? 'Save Category Changes' : 'Create Category'}
          </button>
        </form>
      </div>
    </div>
  );
}

export function DuplicatesSection({ onAssign }) {
  const [items, setItems] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getDuplicates();
      setItems(res.duplicates || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState message="Loading duplicate review queue..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-4">
      <div className="bg-amber-50 border border-amber-200 rounded-card p-4 text-sm text-amber-900 flex items-start justify-between gap-3">
        <div className="flex items-start gap-3">
          <CopyCheck className="w-5 h-5 text-amber-600 shrink-0 mt-0.5" />
          <div>
            <div className="font-semibold">Duplicate Complaint Review ({items.length} flagged)</div>
            <p className="text-xs mt-0.5">
              Flagged automatically using GPS proximity, category match, text similarity, and perceptual image hash (pHash). Duplicates are never auto-deleted.
            </p>
          </div>
        </div>
        <button
          type="button"
          onClick={load}
          className="px-3 py-1.5 rounded-lg text-xs font-semibold bg-white border border-amber-300 text-amber-900 hover:bg-amber-100 shrink-0"
        >
          Refresh
        </button>
      </div>

      {items.length === 0 ? (
        <EmptyState
          icon={CopyCheck}
          title="No duplicate flags"
          description="Potential duplicate grievances flagged by the multi-signal detector will appear here."
        />
      ) : (
        <div className="space-y-4">
          {items.map(({ complaint, verification, matched_complaint }) => (
            <div
              key={complaint.id}
              className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-4"
            >
              <div className="flex flex-wrap items-center justify-between gap-2 border-b border-slate-100 pb-3">
                <div className="flex items-center gap-2">
                  <AlertTriangle className="w-4 h-4 text-amber-600" />
                  <span className="font-heading font-semibold text-navy text-sm">
                    Potential Duplicate Match
                  </span>
                  <span className="text-[11px] font-semibold px-2 py-0.5 rounded-full bg-amber-100 text-amber-800">
                    Confidence: {verification?.confidence_percent ?? 0}%
                  </span>
                </div>
                <div className="flex items-center gap-2">
                  {onAssign && (
                    <button
                      type="button"
                      onClick={() => onAssign(complaint)}
                      className="px-3 py-1 rounded-lg text-xs font-semibold bg-teal-50 text-civic-teal border border-teal-200 hover:bg-teal-100"
                    >
                      Assign / Review
                    </button>
                  )}
                  <Link
                    to={`/complaints/${complaint.tracking_code}`}
                    className="px-3 py-1 rounded-lg text-xs font-semibold border border-slate-300 text-navy hover:bg-slate-50"
                  >
                    Inspect
                  </Link>
                </div>
              </div>

              <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                {[
                  { label: 'Flagged Complaint', item: complaint },
                  { label: 'Matched Existing Complaint', item: matched_complaint },
                ].map(({ label, item }) => (
                  <div key={label} className="rounded-xl bg-civic-bg border border-civic-border p-3.5 space-y-2">
                    <div className="text-[10px] font-bold uppercase tracking-wider text-slate-500">{label}</div>
                    {item ? (
                      <>
                        <div className="flex items-center justify-between gap-2">
                          <Link
                            to={`/complaints/${item.tracking_code}`}
                            className="font-mono text-xs font-bold text-civic-teal hover:underline"
                          >
                            #{item.tracking_code}
                          </Link>
                          <StatusBadge status={item.status} />
                        </div>
                        <div className="font-semibold text-sm text-navy">{item.title}</div>
                        <div className="text-xs text-slate-500">
                          {item.category} · {item.address_label || `${item.latitude}, ${item.longitude}`}
                        </div>
                        <div className="text-[11px] text-slate-400">
                          Submitted {formatDateTime(item.created_at)}
                        </div>
                        {item.image_url && (
                          <div className="rounded-lg bg-white border border-slate-200 p-1.5">
                            <AuthImage
                              src={item.image_url}
                              alt={item.title}
                              className="w-full h-36 object-contain rounded"
                            />
                          </div>
                        )}
                      </>
                    ) : (
                      <p className="text-xs text-slate-500">Matched complaint details unavailable.</p>
                    )}
                  </div>
                ))}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function HotspotsSection() {
  const [days, setDays] = useState(90);
  const [data, setData] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async (windowDays) => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getHotspots(windowDays);
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load(days);
  }, [days, load]);

  return (
    <div className="space-y-4">
      <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-heading font-bold text-navy text-base flex items-center gap-2">
            <Flame className="w-5 h-5 text-orange-500" />
            Location Hotspots & Recurring Issues
          </h3>
          <p className="text-xs text-slate-500 mt-0.5">
            Computed via deterministic database aggregation over stored complaint coordinates and wards.
          </p>
        </div>
        <select
          value={days}
          onChange={(e) => setDays(Number(e.target.value))}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value={30}>Last 30 days</option>
          <option value={90}>Last 90 days</option>
          <option value={180}>Last 180 days</option>
          <option value={365}>Last 12 months</option>
        </select>
      </div>

      {error && <ErrorBanner message={error} onRetry={() => load(days)} />}
      {loading ? (
        <LoadingState message="Analyzing location hotspots..." />
      ) : !data?.hotspots?.length ? (
        <EmptyState
          icon={MapPin}
          title="No complaint data in this window"
          description="Hotspot analytics appear once complaints fall within the selected timeframe."
        />
      ) : (
        <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Ward / Area</th>
                <th className="px-4 py-3">Top Category</th>
                <th className="px-4 py-3 text-center">Total</th>
                <th className="px-4 py-3 text-center">Pending</th>
                <th className="px-4 py-3 text-center">Resolved</th>
                <th className="px-4 py-3 text-center">Critical / Urgent</th>
                <th className="px-4 py-3">Pattern</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {data.hotspots.map((h) => (
                <tr key={h.area} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-navy">{h.area}</div>
                    <div className="text-[11px] font-mono text-slate-400">
                      {h.center_lat}, {h.center_lng}
                    </div>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-700">{h.top_category || '—'}</td>
                  <td className="px-4 py-3 text-center font-bold text-navy">{h.total}</td>
                  <td className="px-4 py-3 text-center font-bold text-amber-600">{h.pending}</td>
                  <td className="px-4 py-3 text-center font-semibold text-emerald-700">{h.resolved}</td>
                  <td className="px-4 py-3 text-center font-semibold text-red-600">{h.critical_or_urgent}</td>
                  <td className="px-4 py-3">
                    <span
                      className={`text-[11px] font-semibold px-2 py-0.5 rounded-full ${
                        h.recurring ? 'bg-orange-100 text-orange-800' : 'bg-slate-100 text-slate-600'
                      }`}
                    >
                      {h.recurring ? 'Recurring Area' : 'Single Report'}
                    </span>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}
    </div>
  );
}

export function StorageSection() {
  const toast = useToast();
  const [stats, setStats] = useState(null);
  const [loading, setLoading] = useState(true);
  const [cleaning, setCleaning] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getStorageStats();
      setStats(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleCleanup = async () => {
    setCleaning(true);
    try {
      const res = await platformService.cleanupOrphanedFiles();
      toast.success(
        `Removed ${res.removed_count} orphaned file(s), reclaiming ${formatBytes(res.reclaimed_bytes)}.`
      );
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setCleaning(false);
    }
  };

  if (loading) return <LoadingState message="Inspecting backend storage..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!stats) return null;

  return (
    <div className="space-y-6">
      <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
        <div className="flex flex-wrap items-center justify-between gap-3">
          <div>
            <h3 className="font-heading font-bold text-navy text-lg flex items-center gap-2">
              <HardDrive className="w-5 h-5 text-civic-teal" />
              Storage Capacity & Health
            </h3>
            <p className="text-xs text-slate-500 mt-0.5">
              Backend: <span className="font-mono">{stats.storage_backend}</span>
            </p>
          </div>
          <button
            type="button"
            onClick={load}
            className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-300 text-navy hover:bg-slate-50"
          >
            <RefreshCw className="w-3.5 h-3.5" /> Refresh
          </button>
        </div>

        <div>
          <div className="flex justify-between text-xs font-semibold text-navy mb-1">
            <span>{stats.total_mb} MB used</span>
            <span>{stats.quota_mb} MB configured quota ({stats.usage_percent}%)</span>
          </div>
          <div className="w-full h-3 rounded-full bg-slate-100 overflow-hidden">
            <div
              className={`h-full rounded-full transition-all ${
                stats.usage_percent > 85 ? 'bg-red-500' : stats.usage_percent > 60 ? 'bg-amber-500' : 'bg-civic-teal'
              }`}
              style={{ width: `${Math.min(100, Math.max(2, stats.usage_percent))}%` }}
            />
          </div>
        </div>

        <div className="grid grid-cols-2 lg:grid-cols-4 gap-3 pt-2">
          <div className="rounded-xl bg-civic-bg border border-civic-border p-3">
            <div className="text-xs text-slate-500">Files on Disk</div>
            <div className="font-heading text-xl font-bold text-navy">{stats.total_disk_files}</div>
          </div>
          <div className="rounded-xl bg-civic-bg border border-civic-border p-3">
            <div className="text-xs text-slate-500">DB Image Records</div>
            <div className="font-heading text-xl font-bold text-navy">{stats.total_db_image_records}</div>
          </div>
          <div className="rounded-xl bg-civic-bg border border-civic-border p-3">
            <div className="text-xs text-slate-500">Dedup Savings</div>
            <div className="font-heading text-xl font-bold text-emerald-700">
              {formatBytes(stats.potential_duplicate_bytes)}
            </div>
            <div className="text-[10px] text-slate-400">{stats.duplicate_file_references} shared ref(s)</div>
          </div>
          <div className="rounded-xl bg-civic-bg border border-civic-border p-3">
            <div className="text-xs text-slate-500">Orphaned Files</div>
            <div className={`font-heading text-xl font-bold ${stats.orphaned_files_count > 0 ? 'text-amber-600' : 'text-navy'}`}>
              {stats.orphaned_files_count}
            </div>
          </div>
        </div>
      </div>

      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
          <h4 className="font-heading font-semibold text-navy text-sm">Breakdown by Image Type</h4>
          <div className="space-y-2">
            {Object.entries(stats.by_type || {}).length === 0 ? (
              <p className="text-xs text-slate-500">No tracked image records yet.</p>
            ) : (
              Object.entries(stats.by_type).map(([type, info]) => (
                <div key={type} className="flex items-center justify-between text-sm rounded-lg bg-slate-50 px-3 py-2">
                  <span className="capitalize font-medium text-navy">{type}</span>
                  <span className="text-xs text-slate-600">
                    {info.count} file{info.count === 1 ? '' : 's'} · {formatBytes(info.bytes)}
                  </span>
                </div>
              ))
            )}
          </div>

          <h4 className="font-heading font-semibold text-navy text-sm pt-2">Breakdown by Category</h4>
          <div className="space-y-2">
            {(stats.by_category || []).map((row) => (
              <div key={row.category} className="flex items-center justify-between text-xs rounded-lg bg-slate-50 px-3 py-2">
                <span className="font-medium text-navy">{row.category}</span>
                <span className="text-slate-600">
                  {row.count} file{row.count === 1 ? '' : 's'} · {formatBytes(row.bytes)}
                </span>
              </div>
            ))}
          </div>
        </div>

        <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
          <div className="flex items-center justify-between">
            <h4 className="font-heading font-semibold text-navy text-sm">Orphaned File Cleanup</h4>
            <button
              type="button"
              disabled={cleaning || stats.orphaned_files_count === 0}
              onClick={handleCleanup}
              className="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg text-xs font-semibold text-white bg-red-600 hover:bg-red-700 disabled:opacity-40"
            >
              {cleaning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Trash2 className="w-3.5 h-3.5" />}
              Clean Up ({stats.orphaned_files_count})
            </button>
          </div>
          <p className="text-xs text-slate-500">
            Removes only unreferenced files inside the configured upload directory. Never deletes photos referenced by complaints or image records.
          </p>
          {stats.orphaned_files?.length > 0 ? (
            <div className="max-h-52 overflow-y-auto space-y-1.5">
              {stats.orphaned_files.map((f) => (
                <div key={f.filename} className="flex items-center justify-between text-xs font-mono bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5">
                  <span className="truncate pr-2">{f.filename}</span>
                  <span className="shrink-0 text-amber-800">{formatBytes(f.size_bytes)}</span>
                </div>
              ))}
            </div>
          ) : (
            <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-800">
              All files on disk are cleanly linked to database records.
            </div>
          )}
        </div>
      </div>
    </div>
  );
}

const SETTING_META = {
  max_upload_mb: { label: 'Max Upload Size (MB)', hint: 'Maximum file size per photograph.' },
  max_images_per_complaint: { label: 'Max Images per Complaint', hint: 'Upper limit of evidence photos per submission.' },
  storage_quota_mb: { label: 'Storage Quota (MB)', hint: 'Warning/monitoring threshold shown in Storage tab.' },
  ai_confidence_threshold: { label: 'AI Confidence Threshold (0–1)', hint: 'Below this threshold complaints route to human review.' },
  duplicate_radius_meters: { label: 'Duplicate GPS Radius (meters)', hint: 'Spatial radius checked for nearby duplicate reports.' },
  duplicate_hash_distance: { label: 'Duplicate Image pHash Distance', hint: 'Maximum Hamming distance for near-duplicate photo matching.' },
};

export function SettingsSection() {
  const toast = useToast();
  const [rows, setRows] = useState([]);
  const [draft, setDraft] = useState({});
  const [loading, setLoading] = useState(true);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const settings = await platformService.getSettings();
      setRows(settings);
      const map = {};
      settings.forEach((s) => {
        map[s.key] = s.value;
      });
      setDraft(map);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await platformService.updateSettings(draft);
      toast.success('Platform settings saved.');
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (loading) return <LoadingState message="Loading platform settings..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <form onSubmit={handleSave} className="max-w-3xl bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5">
      <div>
        <h3 className="font-heading font-bold text-navy text-lg flex items-center gap-2">
          <Settings className="w-5 h-5 text-civic-teal" />
          Platform Configuration Settings
        </h3>
        <p className="text-xs text-slate-500 mt-0.5">
          All values are persisted in the database and validated as positive numbers.
        </p>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        {rows.map((s) => {
          const meta = SETTING_META[s.key] || { label: s.key, hint: s.description || '' };
          return (
            <div key={s.key} className="rounded-xl bg-civic-bg border border-civic-border p-3.5 space-y-1">
              <label className="block text-xs font-bold text-navy">{meta.label}</label>
              <input
                type="number"
                step="any"
                min="0.01"
                required
                value={draft[s.key] ?? ''}
                onChange={(e) => setDraft({ ...draft, [s.key]: e.target.value })}
                className="w-full rounded-lg border border-slate-300 bg-white px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
              <div className="text-[11px] text-slate-500">{s.description || meta.hint}</div>
            </div>
          );
        })}
      </div>

      <div className="flex justify-end pt-2">
        <button
          type="submit"
          disabled={saving}
          className="inline-flex items-center gap-1.5 px-5 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60"
        >
          {saving ? <Loader2 className="w-4 h-4 animate-spin" /> : <Save className="w-4 h-4" />}
          Save Settings
        </button>
      </div>
    </form>
  );
}

export function EscalationsSection() {
  const toast = useToast();
  const [data, setData] = useState({ overdue_complaints: [], escalations: [], overdue_count: 0 });
  const [loading, setLoading] = useState(true);
  const [checking, setChecking] = useState(false);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getEscalations();
      setData(res);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  const handleRunScan = async () => {
    setChecking(true);
    try {
      const res = await platformService.checkSlaEscalations();
      toast.success(
        `Checked ${res.checked_overdue_count} overdue complaint(s). Newly escalated: ${res.newly_escalated_count}.`
      );
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setChecking(false);
    }
  };

  if (loading) return <LoadingState message="Loading SLA overdue & escalation records..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return (
    <div className="space-y-6">
      <div className="bg-red-50 border border-red-200 rounded-card p-4 flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-heading font-bold text-red-900 text-base flex items-center gap-2">
            <AlertTriangle className="w-5 h-5 text-red-600" />
            SLA Overdue & Escalation Monitor ({data.overdue_count} overdue)
          </h3>
          <p className="text-xs text-red-800 mt-0.5">
            Automatically flags complaints exceeding their category deadline, notifies officers/citizens, and logs escalation history.
          </p>
        </div>
        <button
          type="button"
          disabled={checking}
          onClick={handleRunScan}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold text-white bg-red-600 hover:bg-red-700 disabled:opacity-60"
        >
          {checking ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
          Run Escalation Check
        </button>
      </div>

      <div className="space-y-3">
        <h4 className="font-heading font-semibold text-navy text-sm">Currently Overdue Complaints</h4>
        {data.overdue_complaints.length === 0 ? (
          <EmptyState
            icon={AlertTriangle}
            title="No overdue complaints"
            description="All active grievances are currently within their configured SLA resolution deadlines."
          />
        ) : (
          <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Tracking</th>
                  <th className="px-4 py-3">Complaint</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Deadline</th>
                  <th className="px-4 py-3">Escalation</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {data.overdue_complaints.map((c) => (
                  <tr key={c.id} className="hover:bg-slate-50/70">
                    <td className="px-4 py-3 font-mono text-xs font-bold text-civic-teal">
                      <Link to={`/complaints/${c.tracking_code}`} className="hover:underline">
                        #{c.tracking_code}
                      </Link>
                    </td>
                    <td className="px-4 py-3">
                      <div className="font-semibold text-navy">{c.title}</div>
                      <div className="text-xs text-slate-500">{c.department_name || 'Unassigned'} · {c.assigned_officer_name || 'No officer'}</div>
                    </td>
                    <td className="px-4 py-3"><PriorityBadge priority={c.priority} /></td>
                    <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                    <td className="px-4 py-3 text-xs text-red-700 font-semibold whitespace-nowrap">
                      {formatDateTime(c.sla_deadline_at)}
                    </td>
                    <td className="px-4 py-3 text-xs">
                      {c.is_escalated ? (
                        <span className="px-2 py-0.5 rounded-full bg-red-100 text-red-800 font-semibold">
                          Level {c.escalation_level}
                        </span>
                      ) : (
                        <span className="text-slate-500">Pending scan</span>
                      )}
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </div>

      {data.escalations.length > 0 && (
        <div className="space-y-3">
          <h4 className="font-heading font-semibold text-navy text-sm">Escalation History Log</h4>
          <div className="space-y-2">
            {data.escalations.map((e) => (
              <div key={e.id} className="bg-white rounded-xl border border-civic-border p-3.5 text-xs flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-civic-teal">#{e.tracking_code}</span>{' '}
                  <span className="font-semibold text-red-700">Level {e.escalation_level}</span> — {e.reason}
                </div>
                <span className="text-slate-400">{formatDateTime(e.created_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}
    </div>
  );
}

export function OfficerPerformanceSection() {
  const [officers, setOfficers] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getOfficerPerformance();
      setOfficers(res.officers || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState message="Calculating officer performance..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return officers.length === 0 ? (
    <EmptyState icon={Users} title="No officers found" description="Create municipal officers under Staff Management." />
  ) : (
    <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
      <table className="w-full text-sm text-left">
        <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
          <tr>
            <th className="px-4 py-3">Officer</th>
            <th className="px-4 py-3">Department</th>
            <th className="px-4 py-3 text-center">Total Assigned</th>
            <th className="px-4 py-3 text-center">Active</th>
            <th className="px-4 py-3 text-center">Resolved</th>
            <th className="px-4 py-3 text-center">Overdue</th>
            <th className="px-4 py-3 text-right">Avg Resolution</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {officers.map((o) => (
            <tr key={o.officer_id} className="hover:bg-slate-50/70">
              <td className="px-4 py-3">
                <div className="font-semibold text-navy">{o.full_name}</div>
                <div className="text-[11px] text-slate-500">{o.designation}</div>
              </td>
              <td className="px-4 py-3 text-xs text-slate-700">{o.department_name}</td>
              <td className="px-4 py-3 text-center font-semibold text-navy">{o.total_assigned}</td>
              <td className="px-4 py-3 text-center font-semibold text-amber-600">{o.active}</td>
              <td className="px-4 py-3 text-center font-semibold text-emerald-700">{o.resolved}</td>
              <td className="px-4 py-3 text-center font-semibold text-red-600">{o.overdue}</td>
              <td className="px-4 py-3 text-right text-xs font-medium text-slate-700">
                {o.avg_resolution_hours > 0 ? `${o.avg_resolution_hours} hrs` : '—'}
              </td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}

export function AuditLogsSection() {
  const [logs, setLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await platformService.getAuditLogs();
      setLogs(res.logs || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    load();
  }, [load]);

  if (loading) return <LoadingState message="Loading security & admin audit logs..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;

  return logs.length === 0 ? (
    <EmptyState icon={Settings} title="No audit events yet" description="Administrative assignments, overrides, escalations, and security events will be recorded here." />
  ) : (
    <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
      <table className="w-full text-xs text-left">
        <thead className="bg-slate-50 border-b border-civic-border uppercase text-slate-500">
          <tr>
            <th className="px-4 py-3">Timestamp</th>
            <th className="px-4 py-3">Actor</th>
            <th className="px-4 py-3">Action</th>
            <th className="px-4 py-3">Entity</th>
            <th className="px-4 py-3">Details</th>
          </tr>
        </thead>
        <tbody className="divide-y divide-slate-100">
          {logs.map((l) => (
            <tr key={l.id} className="hover:bg-slate-50/70">
              <td className="px-4 py-2.5 whitespace-nowrap text-slate-500">{formatDateTime(l.created_at)}</td>
              <td className="px-4 py-2.5 font-semibold text-navy">{l.actor_name} <span className="font-normal text-slate-400">({l.actor_role})</span></td>
              <td className="px-4 py-2.5 font-mono text-civic-teal font-semibold">{l.action}</td>
              <td className="px-4 py-2.5">{l.entity_type} {l.entity_id ? `#${l.entity_id}` : ''}</td>
              <td className="px-4 py-2.5 font-mono text-[11px] text-slate-600 max-w-xs truncate">{JSON.stringify(l.details)}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
