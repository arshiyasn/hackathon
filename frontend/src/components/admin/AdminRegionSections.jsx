import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { CheckCircle2, Loader2, MessageSquare, Settings, Sparkles, Star, Zap } from 'lucide-react';
import { PriorityBadge, StatusBadge } from '../common/Badges';
import { SlaBadge } from '../common/SlaBadge';
import { LoadingState } from '../common/States';
import { regionService } from '../../services/regionService';
import { useToast } from '../../context/ToastContext';
import { FEEDBACK_CATEGORIES } from '../../utils/constants';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function IntelligentQueueSection({ activeRegionId, onChanged }) {
  const toast = useToast();
  const [queue, setQueue] = useState([]);
  const [loading, setLoading] = useState(true);
  const [busyId, setBusyId] = useState(null);

  const loadQueue = useCallback(async () => {
    setLoading(true);
    try {
      const params = activeRegionId ? { municipality_id: activeRegionId } : {};
      const res = await regionService.getQueue(params);
      setQueue(res.queue || []);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeRegionId, toast]);

  useEffect(() => {
    loadQueue();
  }, [loadQueue]);

  const handleAutoAssign = async (item) => {
    setBusyId(item.id);
    try {
      const res = await regionService.autoAssign(item.tracking_code);
      toast.success(res.message || 'Auto-assigned successfully.');
      await loadQueue();
      onChanged?.();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  if (loading) return <LoadingState message="Loading prioritized complaint queue..." />;

  return (
    <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-2">
        <div>
          <h2 className="font-heading font-bold text-navy text-base">Intelligent Fair Complaint Queue</h2>
          <p className="text-xs text-slate-500">
            Backend-ordered by Urgent &gt; High &gt; Normal, safety indicators, affected citizens, SLA deadline, and anti-starvation aging.
          </p>
        </div>
        <button type="button" onClick={loadQueue} className="px-3 py-1.5 rounded-lg border border-slate-300 text-xs font-semibold hover:bg-slate-50">
          Refresh Queue
        </button>
      </div>
      <div className="overflow-x-auto">
        <table className="w-full text-xs">
          <thead>
            <tr className="text-left uppercase text-slate-500 border-b border-slate-200">
              <th className="py-2 pr-3">Rank</th>
              <th className="py-2 pr-3">ID</th>
              <th className="py-2 pr-3">Title / Category</th>
              <th className="py-2 pr-3">Final Priority</th>
              <th className="py-2 pr-3">AI Rec.</th>
              <th className="py-2 pr-3">Score</th>
              <th className="py-2 pr-3">Wait (hrs)</th>
              <th className="py-2 pr-3">SLA</th>
              <th className="py-2 pr-3">Status</th>
              <th className="py-2">Action</th>
            </tr>
          </thead>
          <tbody className="divide-y divide-slate-100">
            {queue.map((q) => (
              <tr key={q.id} className="hover:bg-slate-50">
                <td className="py-2.5 pr-3 font-extrabold text-navy">#{q.queue_rank}</td>
                <td className="py-2.5 pr-3">
                  <Link to={`/complaints/${q.tracking_code}`} className="font-mono font-semibold text-civic-teal hover:underline">
                    {q.tracking_code}
                  </Link>
                </td>
                <td className="py-2.5 pr-3">
                  <div className="font-semibold text-navy max-w-xs truncate">{q.title}</div>
                  <div className="text-[11px] text-slate-500">{q.category} · {q.ward || q.city}</div>
                </td>
                <td className="py-2.5 pr-3"><PriorityBadge priority={q.priority} /></td>
                <td className="py-2.5 pr-3">
                  {q.ai_recommended_priority ? <PriorityBadge priority={q.ai_recommended_priority} /> : '—'}
                </td>
                <td className="py-2.5 pr-3 font-mono font-bold text-navy">
                  {q.queue_score}
                  {q.starvation_boosted && <span className="ml-1 text-[10px] text-amber-700 font-semibold">(Aged)</span>}
                </td>
                <td className="py-2.5 pr-3">{q.waiting_hours}h</td>
                <td className="py-2.5 pr-3"><SlaBadge complaint={q} /></td>
                <td className="py-2.5 pr-3"><StatusBadge status={q.status} /></td>
                <td className="py-2.5">
                  {!q.assigned_officer_id ? (
                    <button
                      type="button"
                      disabled={busyId === q.id}
                      onClick={() => handleAutoAssign(q)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-civic-teal text-white font-semibold hover:bg-civic-teal-dark disabled:opacity-60"
                    >
                      <Zap className="w-3 h-3" />
                      {busyId === q.id ? 'Routing...' : 'Auto-Assign'}
                    </button>
                  ) : (
                    <span className="text-emerald-700 font-semibold">{q.assigned_officer_name || 'Assigned'}</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}

export function AdminFeedbackSection({ activeRegionId }) {
  const toast = useToast();
  const [data, setData] = useState({ feedback: [], avg_rating: 0, open_count: 0, recurring_issues: [] });
  const [filters, setFilters] = useState({ category: '', status: '', rating: '' });
  const [replyText, setReplyText] = useState({});
  const [loading, setLoading] = useState(true);

  const loadFeedback = useCallback(async () => {
    setLoading(true);
    try {
      const params = { ...filters };
      if (activeRegionId) params.municipality_id = activeRegionId;
      Object.keys(params).forEach((k) => { if (!params[k]) delete params[k]; });
      const res = await regionService.getAdminFeedback(params);
      setData(res);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeRegionId, filters, toast]);

  useEffect(() => {
    loadFeedback();
  }, [loadFeedback]);

  const handleRespond = async (id, status) => {
    try {
      await regionService.respondToFeedback(id, {
        admin_response: replyText[id] || undefined,
        status,
      });
      toast.success(`Feedback marked ${status}.`);
      await loadFeedback();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  return (
    <div className="space-y-4">
      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5">
          <div className="text-xs text-slate-500 font-medium">Regional Average Rating</div>
          <div className="font-heading text-2xl font-extrabold text-navy flex items-center gap-1.5 mt-1">
            <Star className="w-5 h-5 text-amber-400 fill-amber-400" />
            {data.avg_rating || '0.0'} / 5
          </div>
        </div>
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5">
          <div className="text-xs text-slate-500 font-medium">Total Feedback Entries</div>
          <div className="font-heading text-2xl font-extrabold text-navy mt-1">{data.total || 0}</div>
        </div>
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5">
          <div className="text-xs text-slate-500 font-medium">Open / Awaiting Response</div>
          <div className="font-heading text-2xl font-extrabold text-amber-600 mt-1">{data.open_count || 0}</div>
        </div>
      </div>

      <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
        <div className="flex flex-wrap items-center gap-3">
          <h2 className="font-heading font-bold text-navy text-base mr-auto flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-civic-teal" />
            Regional Feedback Management
          </h2>
          <select value={filters.category} onChange={(e) => setFilters({ ...filters, category: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs bg-white">
            <option value="">All Categories</option>
            {FEEDBACK_CATEGORIES.map((c) => <option key={c.value} value={c.value}>{c.label}</option>)}
          </select>
          <select value={filters.rating} onChange={(e) => setFilters({ ...filters, rating: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs bg-white">
            <option value="">All Ratings</option>
            {[5, 4, 3, 2, 1].map((r) => <option key={r} value={r}>{r} Stars</option>)}
          </select>
          <select value={filters.status} onChange={(e) => setFilters({ ...filters, status: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-1.5 text-xs bg-white">
            <option value="">All Statuses</option>
            <option value="open">Open</option>
            <option value="reviewed">Reviewed</option>
            <option value="resolved">Resolved</option>
          </select>
        </div>

        {loading ? (
          <LoadingState message="Loading feedback..." />
        ) : data.feedback.length === 0 ? (
          <div className="text-sm text-slate-500 text-center py-8">No feedback matches your filter for this region.</div>
        ) : (
          <div className="space-y-3">
            {data.feedback.map((fb) => (
              <div key={fb.id} className="rounded-xl border border-slate-200 p-4 space-y-2 text-xs">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-navy">{fb.citizen_name}</span>
                    <span className="px-2 py-0.5 rounded bg-slate-100 text-slate-600 uppercase font-semibold">{fb.category?.replace(/_/g, ' ')}</span>
                    {fb.tracking_code && <span className="font-mono text-civic-teal">{fb.tracking_code}</span>}
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="font-bold text-amber-600">{fb.rating}/5 ★</span>
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 uppercase font-semibold">{fb.status}</span>
                  </div>
                </div>
                {fb.comment && <p className="text-sm text-slate-700">{fb.comment}</p>}
                <div className="text-[11px] text-slate-400">{formatDate(fb.created_at)}</div>
                <div className="flex flex-wrap gap-2 pt-1">
                  <input
                    placeholder="Write response to citizen..."
                    value={replyText[fb.id] ?? fb.admin_response ?? ''}
                    onChange={(e) => setReplyText({ ...replyText, [fb.id]: e.target.value })}
                    className="flex-1 min-w-[200px] rounded-xl border border-slate-300 px-3 py-1.5 text-xs"
                  />
                  <button type="button" onClick={() => handleRespond(fb.id, 'reviewed')} className="px-3 py-1.5 rounded-lg border border-civic-teal text-civic-teal font-semibold hover:bg-teal-50">
                    Respond & Mark Reviewed
                  </button>
                  <button type="button" onClick={() => handleRespond(fb.id, 'resolved')} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700">
                    Mark Resolved
                  </button>
                </div>
              </div>
            ))}
          </div>
        )}
      </div>
    </div>
  );
}

export function RegionChangeRequestsSection({ activeRegionId }) {
  const toast = useToast();
  const [requests, setRequests] = useState([]);
  const [loading, setLoading] = useState(true);

  const load = useCallback(async () => {
    setLoading(true);
    try {
      const params = activeRegionId ? { municipality_id: activeRegionId } : {};
      const rows = await regionService.getRegionChangeRequests(params);
      setRequests(rows);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [activeRegionId, toast]);

  useEffect(() => {
    load();
  }, [load]);

  const handleDecision = async (reqId, decision) => {
    try {
      await regionService.reviewRegionChangeRequest(reqId, {
        decision,
        review_note: decision === 'approved' ? 'Relocation details verified.' : 'Insufficient address verification.',
      });
      toast.success(`Region change request ${decision}.`);
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    }
  };

  if (loading) return <LoadingState message="Loading region change requests..." />;

  return (
    <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
      <h2 className="font-heading font-bold text-navy text-base">Citizen Region Change Verification Requests</h2>
      {requests.length === 0 ? (
        <div className="text-sm text-slate-500 py-6 text-center">No relocation requests for this region.</div>
      ) : (
        <div className="space-y-3">
          {requests.map((r) => (
            <div key={r.id} className="rounded-xl border border-slate-200 p-4 text-xs flex flex-wrap items-center justify-between gap-3">
              <div className="space-y-1">
                <div className="font-bold text-navy text-sm">{r.user_name} ({r.user_email})</div>
                <div>
                  <span className="text-slate-500">{r.old_municipality_name || 'Unassigned'}</span>
                  <span className="mx-2 font-bold text-civic-teal">→</span>
                  <span className="font-semibold text-navy">{r.new_municipality_name}</span>
                </div>
                <div className="text-slate-600">New address: {r.new_address}</div>
                <div className="text-slate-500">Reason: {r.reason}</div>
              </div>
              <div className="flex items-center gap-2">
                {r.status === 'pending' ? (
                  <>
                    <button type="button" onClick={() => handleDecision(r.id, 'approved')} className="px-3 py-1.5 rounded-lg bg-emerald-600 text-white font-semibold hover:bg-emerald-700">
                      Approve
                    </button>
                    <button type="button" onClick={() => handleDecision(r.id, 'rejected')} className="px-3 py-1.5 rounded-lg bg-red-600 text-white font-semibold hover:bg-red-700">
                      Reject
                    </button>
                  </>
                ) : (
                  <span className="px-2.5 py-1 rounded-full bg-slate-100 uppercase font-semibold">{r.status}</span>
                )}
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}

export function RegionalSettingsSection({ activeRegionId }) {
  const toast = useToast();
  const [muni, setMuni] = useState(null);
  const [sla, setSla] = useState({ urgent: 4, high: 24, normal: 48 });
  const [contactEmail, setContactEmail] = useState('');
  const [contactPhone, setContactPhone] = useState('');
  const [saving, setSaving] = useState(false);

  useEffect(() => {
    if (!activeRegionId) return;
    regionService
      .getRegionalSettings(activeRegionId)
      .then((m) => {
        setMuni(m);
        setSla({
          urgent: m.sla_config?.urgent ?? 4,
          high: m.sla_config?.high ?? 24,
          normal: m.sla_config?.normal ?? 48,
        });
        setContactEmail(m.contact_email || '');
        setContactPhone(m.contact_phone || '');
      })
      .catch(() => {});
  }, [activeRegionId]);

  const handleSave = async (e) => {
    e.preventDefault();
    setSaving(true);
    try {
      await regionService.updateRegionalSettings({
        municipality_id: Number(activeRegionId),
        sla_config: {
          critical: Number(sla.urgent),
          urgent: Number(sla.urgent),
          high: Number(sla.high),
          normal: Number(sla.normal),
          medium: Number(sla.normal),
        },
        contact_email: contactEmail,
        contact_phone: contactPhone,
      });
      toast.success('Regional SLA and authority settings saved.');
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  if (!muni) return <LoadingState message="Loading regional settings..." />;

  return (
    <form onSubmit={handleSave} className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5 max-w-2xl">
      <div className="flex items-center gap-2">
        <Settings className="w-5 h-5 text-civic-teal" />
        <div>
          <h2 className="font-heading font-bold text-navy text-base">{muni.name} — Regional Settings</h2>
          <p className="text-xs text-slate-500">Configure SLA targets (in hours) and official municipal contact details.</p>
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-3 gap-4">
        <div>
          <label className="block text-xs font-semibold text-red-700 mb-1">Urgent SLA (hours)</label>
          <input type="number" min="1" max="720" value={sla.urgent} onChange={(e) => setSla({ ...sla, urgent: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-amber-700 mb-1">High SLA (hours)</label>
          <input type="number" min="1" max="720" value={sla.high} onChange={(e) => setSla({ ...sla, high: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-blue-700 mb-1">Normal SLA (hours)</label>
          <input type="number" min="1" max="720" value={sla.normal} onChange={(e) => setSla({ ...sla, normal: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
        </div>
      </div>

      <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
        <div>
          <label className="block text-xs font-semibold text-navy mb-1">Contact Email</label>
          <input type="email" value={contactEmail} onChange={(e) => setContactEmail(e.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
        </div>
        <div>
          <label className="block text-xs font-semibold text-navy mb-1">Contact Phone</label>
          <input type="text" value={contactPhone} onChange={(e) => setContactPhone(e.target.value)} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
        </div>
      </div>

      <div className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs text-slate-600 space-y-1">
        <div><strong>District:</strong> {muni.district} · <strong>State:</strong> Andhra Pradesh</div>
        <div><strong>Boundary Radius:</strong> {muni.radius_km} km</div>
      </div>

      <button type="submit" disabled={saving} className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl bg-civic-teal text-white font-semibold text-sm hover:bg-civic-teal-dark">
        {saving && <Loader2 className="w-4 h-4 animate-spin" />}
        Save Regional Settings
      </button>
    </form>
  );
}

export function AiApproveButton({ complaint, onApproved }) {
  const toast = useToast();
  const [busy, setBusy] = useState(false);

  if (!complaint?.ai_recommended_priority) return null;

  return (
    <button
      type="button"
      disabled={busy || complaint.final_priority_approved}
      onClick={async () => {
        setBusy(true);
        try {
          await regionService.approveAiPriority(complaint.tracking_code);
          toast.success(`Approved AI priority (${complaint.ai_recommended_priority}) for ${complaint.tracking_code}.`);
          onApproved?.();
        } catch (err) {
          toast.error(extractErrorMessage(err));
        } finally {
          setBusy(false);
        }
      }}
      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-purple-50 text-purple-700 border border-purple-200 text-[11px] font-semibold hover:bg-purple-100 disabled:opacity-50"
    >
      {complaint.final_priority_approved ? <CheckCircle2 className="w-3 h-3" /> : <Sparkles className="w-3 h-3" />}
      {complaint.final_priority_approved ? 'Approved' : 'Approve AI'}
    </button>
  );
}
