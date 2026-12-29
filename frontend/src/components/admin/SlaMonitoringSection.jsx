import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowUpRight,
  Bell,
  CheckCircle2,
  Clock,
  FileText,
  Loader2,
  RefreshCw,
  ShieldAlert,
  UserCheck,
  Users,
} from 'lucide-react';
import { StatCard } from '../common/StatCard';
import { SlaBadge } from '../common/SlaBadge';
import { PriorityBadge, StatusBadge } from '../common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../common/States';
import { regionService } from '../../services/regionService';
import { useToast } from '../../context/ToastContext';
import { extractErrorMessage, formatDateTime } from '../../utils/formatters';

function formatHours(val) {
  if (!val || Number.isNaN(Number(val))) return '0h';
  return `${Number(val).toFixed(1)}h`;
}

export function SlaMonitoringSection({ isSuperAdmin = false, municipalityId = null }) {
  const toast = useToast();
  const [data, setData] = useState(null);
  const [officers, setOfficers] = useState([]);
  const [filterKey, setFilterKey] = useState('breached');
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [busyCode, setBusyCode] = useState(null);
  const [error, setError] = useState('');
  const [reassignTarget, setReassignTarget] = useState(null);
  const [selectedOfficerId, setSelectedOfficerId] = useState('');
  const [reassignNote, setReassignNote] = useState('');

  const load = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const params = municipalityId ? { municipality_id: municipalityId } : {};
      if (isSuperAdmin) {
        const [ov, offList] = await Promise.all([
          regionService.saGetSlaOverview(params),
          regionService.saListOfficers(params),
        ]);
        setData(ov);
        setOfficers(offList);
      } else {
        const ov = await regionService.getAdminSlaOverview(params);
        setData(ov);
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [isSuperAdmin, municipalityId]);

  useEffect(() => {
    load();
  }, [load]);

  const handleRunScan = async () => {
    setScanning(true);
    try {
      const res = isSuperAdmin
        ? await regionService.saRunSlaCheck()
        : await regionService.getAdminSlaOverview(municipalityId ? { municipality_id: municipalityId } : {});
      if (isSuperAdmin) {
        toast.success(
          `SLA check completed: ${res.stage2_ack_reminders?.length || 0} reminders, ` +
            `${res.stage3_ack_escalations?.length || 0} unack escalations, ` +
            `${res.stage4_approaching_warnings?.length || 0} approaching warnings, ` +
            `${res.stage5_breach_escalations?.length || 0} breaches.`
        );
      }
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setScanning(false);
    }
  };

  const handleRemind = async (c) => {
    setBusyCode(c.tracking_code);
    try {
      if (isSuperAdmin) {
        await regionService.saSendReminder(c.tracking_code);
      } else {
        await regionService.adminSendReminder(c.tracking_code);
      }
      toast.success(`SLA reminder sent for #${c.tracking_code}.`);
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyCode(null);
    }
  };

  const handleDelayReason = async (c) => {
    const reason = window.prompt(`Enter delay reason for #${c.tracking_code}:`, c.delay_reason || '');
    if (!reason || reason.trim().length < 5) return;
    setBusyCode(c.tracking_code);
    try {
      if (isSuperAdmin) {
        await regionService.saRecordDelayReason(c.tracking_code, reason.trim());
      } else {
        await regionService.adminRecordDelayReason(c.tracking_code, reason.trim());
      }
      toast.success(`Delay reason recorded for #${c.tracking_code}.`);
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyCode(null);
    }
  };

  const handleEscalate = async (c) => {
    const reason = window.prompt(`Reason for escalating #${c.tracking_code} to Super Administrator:`);
    if (!reason || reason.trim().length < 5) return;
    setBusyCode(c.tracking_code);
    try {
      await regionService.adminEscalateToSuperAdmin(c.tracking_code, reason.trim());
      toast.success(`#${c.tracking_code} escalated to Super Administrator.`);
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyCode(null);
    }
  };

  const handleReassignSubmit = async (e) => {
    e.preventDefault();
    if (!reassignTarget || !selectedOfficerId) return;
    setBusyCode(reassignTarget.tracking_code);
    try {
      await regionService.saReassignComplaint(
        reassignTarget.tracking_code,
        Number(selectedOfficerId),
        reassignNote.trim()
      );
      toast.success(`Reassigned #${reassignTarget.tracking_code}.`);
      setReassignTarget(null);
      setSelectedOfficerId('');
      setReassignNote('');
      await load();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyCode(null);
    }
  };

  if (loading) return <LoadingState message="Loading SLA monitoring metrics..." />;
  if (error) return <ErrorBanner message={error} onRetry={load} />;
  if (!data) return null;

  const k = data.kpis || {};
  const scheduler = data.scheduler || {};
  const lists = {
    breached: data.breached_complaints || [],
    unacknowledged: data.unacknowledged_complaints || [],
    approaching: data.approaching_complaints || [],
    overdue: data.overdue_complaints || [],
    awaiting: data.awaiting_acknowledgement_complaints || [],
    escalated: data.escalated_complaints || [],
    newly_assigned: data.newly_assigned_complaints || [],
  };

  const filterTabs = [
    { key: 'breached', label: `SLA Breached (${lists.breached.length})` },
    { key: 'unacknowledged', label: `Unacknowledged 24h+ (${lists.unacknowledged.length})` },
    { key: 'approaching', label: `Approaching Breach (${lists.approaching.length})` },
    { key: 'overdue', label: `Overdue (${lists.overdue.length})` },
    { key: 'awaiting', label: `Awaiting Ack (${lists.awaiting.length})` },
    { key: 'newly_assigned', label: `Newly Assigned (${lists.newly_assigned.length})` },
    { key: 'escalated', label: `Escalated (${lists.escalated.length})` },
  ];

  const visibleRows = lists[filterKey] || [];
  const eligibleOfficersForTarget = reassignTarget
    ? officers.filter(
        (o) => !reassignTarget.municipality_id || o.municipality_id === reassignTarget.municipality_id
      )
    : [];

  return (
    <div className="space-y-6">
      {/* Header & Automation Status */}
      <div className="bg-white rounded-card border border-civic-border shadow-card p-5 flex flex-wrap items-center justify-between gap-4">
        <div className="space-y-1">
          <h3 className="font-heading font-bold text-navy text-base flex items-center gap-2">
            <ShieldAlert className="w-5 h-5 text-civic-teal" />
            {isSuperAdmin ? 'Andhra Pradesh SLA Monitoring & Escalations' : 'Regional SLA Monitoring'}
          </h3>
          <p className="text-xs text-slate-600">
            Standard policy: <strong>48h (2 days) target</strong>, <strong>72h (3 days) maximum</strong>.
            Unacknowledged alerts fire at <strong>12h</strong> (reminder) and <strong>24h</strong> (Super Admin escalation).
          </p>
          <div className="flex flex-wrap items-center gap-3 pt-1 text-[11px] text-slate-500">
            <span className="inline-flex items-center gap-1">
              <span className={`w-2 h-2 rounded-full ${scheduler.running ? 'bg-emerald-500' : 'bg-amber-500'}`} />
              Background Scheduler: {scheduler.running ? `Active (every ${scheduler.interval_seconds}s)` : 'Standby / CLI'}
            </span>
            {scheduler.last_run_at && (
              <span>Last check: {formatDateTime(scheduler.last_run_at)}</span>
            )}
            <span>In-app notifications active (Email/SMS require SMTP/gateway setup)</span>
          </div>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            disabled={scanning}
            onClick={handleRunScan}
            className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60"
          >
            {scanning ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <RefreshCw className="w-3.5 h-3.5" />}
            {isSuperAdmin ? 'Run SLA Check Now' : 'Refresh SLA Status'}
          </button>
        </div>
      </div>

      {/* KPI Strip */}
      <div className="grid grid-cols-2 md:grid-cols-3 lg:grid-cols-5 gap-3">
        <StatCard icon={FileText} label="Total Received" value={k.total_received ?? 0} accent="blue" />
        <StatCard icon={CheckCircle2} label="Resolved ≤ 2 Days" value={k.resolved_within_2_days ?? 0} accent="green" />
        <StatCard icon={Clock} label="Awaiting Ack" value={k.awaiting_acknowledgement ?? 0} accent="amber" />
        <StatCard icon={AlertTriangle} label="Unack (24h+)" value={k.unacknowledged_24h ?? 0} accent="amber" />
        <StatCard icon={AlertTriangle} label="Approaching Breach" value={k.approaching_deadline ?? 0} accent="amber" />
        <StatCard icon={ShieldAlert} label="SLA Breached (72h+)" value={k.sla_breached ?? 0} accent="purple" />
        <StatCard icon={AlertTriangle} label="Overdue Total" value={k.overdue_complaints ?? 0} accent="amber" />
        <StatCard icon={ArrowUpRight} label="Escalated" value={k.escalated_count ?? 0} accent="purple" />
        <StatCard icon={CheckCircle2} label="Total Resolved" value={k.resolved_total ?? 0} accent="green" />
        <StatCard icon={Clock} label="Avg Resolution" value={formatHours(k.avg_resolution_hours)} accent="cyan" />
      </div>

      {/* Queue Tabs */}
      <div className="flex flex-wrap gap-2">
        {filterTabs.map((t) => (
          <button
            key={t.key}
            type="button"
            onClick={() => setFilterKey(t.key)}
            className={`px-3 py-1.5 rounded-xl text-xs font-semibold border transition-colors ${
              filterKey === t.key
                ? 'bg-navy text-white border-navy'
                : 'bg-white text-slate-700 border-slate-300 hover:bg-slate-50'
            }`}
          >
            {t.label}
          </button>
        ))}
      </div>

      {/* Complaints Table */}
      {visibleRows.length === 0 ? (
        <EmptyState
          icon={CheckCircle2}
          title="No complaints in this SLA bucket"
          description="Select another SLA category tab above to inspect active or historical items."
        />
      ) : (
        <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
          <table className="w-full text-xs text-left">
            <thead className="bg-slate-50 border-b border-civic-border uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Tracking / Region</th>
                <th className="px-4 py-3">Complaint & Responsible</th>
                <th className="px-4 py-3">Priority / Status</th>
                <th className="px-4 py-3">Deadline & SLA</th>
                <th className="px-4 py-3">Delay Reason</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {visibleRows.map((c) => (
                <tr key={c.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3 whitespace-nowrap">
                    <Link
                      to={`/complaints/${c.tracking_code}`}
                      className="font-mono font-bold text-civic-teal hover:underline"
                    >
                      #{c.tracking_code}
                    </Link>
                    <div className="text-[10px] text-slate-500 mt-0.5">
                      {c.municipality_name || c.district || 'Andhra Pradesh'}
                    </div>
                  </td>
                  <td className="px-4 py-3 max-w-[260px]">
                    <div className="font-semibold text-navy truncate">{c.title}</div>
                    <div className="text-[11px] text-slate-500">
                      {c.department_name || 'Unassigned'} · {c.assigned_officer_name || 'No officer'}
                    </div>
                    <div className="text-[10px] text-slate-400">
                      Ack: {c.acknowledged_at ? formatDateTime(c.acknowledged_at) : 'Pending'}
                    </div>
                  </td>
                  <td className="px-4 py-3 space-y-1">
                    <PriorityBadge priority={c.priority} />
                    <div><StatusBadge status={c.status} /></div>
                  </td>
                  <td className="px-4 py-3 whitespace-nowrap space-y-1">
                    <div className="text-slate-700 font-medium">{formatDateTime(c.sla_deadline_at)}</div>
                    <SlaBadge complaint={c} compact />
                  </td>
                  <td className="px-4 py-3 max-w-[180px] text-[11px] text-slate-600">
                    {c.delay_reason || <span className="text-slate-400">Not recorded</span>}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap space-x-1.5">
                    <button
                      type="button"
                      disabled={busyCode === c.tracking_code}
                      onClick={() => handleRemind(c)}
                      className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-amber-50 border border-amber-200 text-amber-800 font-semibold hover:bg-amber-100 disabled:opacity-50"
                    >
                      <Bell className="w-3 h-3" /> Remind
                    </button>
                    <button
                      type="button"
                      disabled={busyCode === c.tracking_code}
                      onClick={() => handleDelayReason(c)}
                      className="px-2.5 py-1 rounded-lg bg-slate-100 border border-slate-200 text-slate-700 font-semibold hover:bg-slate-200 disabled:opacity-50"
                    >
                      Delay Reason
                    </button>
                    {isSuperAdmin ? (
                      <button
                        type="button"
                        onClick={() => {
                          setReassignTarget(c);
                          setSelectedOfficerId(c.assigned_officer_id ? String(c.assigned_officer_id) : '');
                          setReassignNote('');
                        }}
                        className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-navy text-white font-semibold hover:bg-navy-light"
                      >
                        <UserCheck className="w-3 h-3" /> Reassign
                      </button>
                    ) : (
                      <button
                        type="button"
                        disabled={busyCode === c.tracking_code}
                        onClick={() => handleEscalate(c)}
                        className="px-2.5 py-1 rounded-lg bg-red-600 text-white font-semibold hover:bg-red-700 disabled:opacity-50"
                      >
                        Escalate
                      </button>
                    )}
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {/* Breakdowns: Department & Officer Pending */}
      <div className="grid grid-cols-1 lg:grid-cols-2 gap-6">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
          <h4 className="font-heading font-semibold text-navy text-sm">Department-wise Pending Complaints</h4>
          {(data.department_pending || []).length === 0 ? (
            <p className="text-xs text-slate-500">No pending department complaints.</p>
          ) : (
            <div className="space-y-2">
              {data.department_pending.map((row) => (
                <div key={row.department_name} className="flex items-center justify-between text-xs rounded-lg bg-slate-50 px-3 py-2">
                  <span className="font-medium text-navy">{row.department_name}</span>
                  <span className="font-bold text-civic-teal">{row.pending_count} pending</span>
                </div>
              ))}
            </div>
          )}
        </div>

        <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
          <h4 className="font-heading font-semibold text-navy text-sm flex items-center gap-1.5">
            <Users className="w-4 h-4 text-civic-teal" />
            Officer-wise Pending Complaints
          </h4>
          {(data.officer_pending || []).length === 0 ? (
            <p className="text-xs text-slate-500">No pending officer assignments.</p>
          ) : (
            <div className="overflow-x-auto">
              <table className="w-full text-xs">
                <thead>
                  <tr className="text-left text-slate-500 border-b border-slate-200">
                    <th className="py-1.5 pr-2">Officer</th>
                    <th className="py-1.5 pr-2">Dept</th>
                    <th className="py-1.5 text-center">Pending</th>
                    <th className="py-1.5 text-center">Unack</th>
                    <th className="py-1.5 text-center">Overdue</th>
                  </tr>
                </thead>
                <tbody className="divide-y divide-slate-100">
                  {data.officer_pending.map((row, idx) => (
                    <tr key={`${row.officer_id ?? 'none'}-${idx}`}>
                      <td className="py-2 pr-2 font-medium text-navy">{row.officer_name}</td>
                      <td className="py-2 pr-2 text-slate-500">{row.department_name}</td>
                      <td className="py-2 text-center font-semibold">{row.pending_count}</td>
                      <td className="py-2 text-center text-amber-700 font-semibold">{row.unacknowledged_count}</td>
                      <td className="py-2 text-center text-red-700 font-semibold">{row.overdue_count}</td>
                    </tr>
                  ))}
                </tbody>
              </table>
            </div>
          )}
        </div>
      </div>

      {/* Escalation Action History */}
      {(data.escalation_history || []).length > 0 && (
        <div className="bg-white rounded-card border border-civic-border shadow-card p-5 space-y-3">
          <h4 className="font-heading font-semibold text-navy text-sm">Escalation & Reminder Action History</h4>
          <div className="space-y-2 max-h-72 overflow-y-auto">
            {data.escalation_history.map((e) => (
              <div key={e.id} className="rounded-xl border border-slate-200 bg-slate-50/70 p-3 text-xs flex flex-wrap items-center justify-between gap-2">
                <div>
                  <span className="font-mono font-bold text-civic-teal">#{e.tracking_code}</span>{' '}
                  <span className="px-2 py-0.5 rounded-full bg-red-100 text-red-800 font-semibold uppercase text-[10px]">
                    {(e.stage || `Level ${e.escalation_level}`).replace(/_/g, ' ')}
                  </span>{' '}
                  <span className="text-slate-700">{e.reason}</span>
                </div>
                <span className="text-slate-400 whitespace-nowrap">{formatDateTime(e.created_at)}</span>
              </div>
            ))}
          </div>
        </div>
      )}

      {/* Reassign Modal (Super Admin) */}
      {reassignTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
          <form
            onSubmit={handleReassignSubmit}
            className="bg-white rounded-2xl border border-civic-border shadow-elevated max-w-md w-full p-6 space-y-4"
          >
            <h4 className="font-heading font-bold text-navy text-base">
              Reassign Delayed Complaint #{reassignTarget.tracking_code}
            </h4>
            <p className="text-xs text-slate-500">
              Previous assignment history will be preserved. The newly assigned officer receives a fresh acknowledgement window.
            </p>
            <div>
              <label className="block text-xs font-semibold text-navy mb-1">Authorized Municipal Officer</label>
              <select
                required
                value={selectedOfficerId}
                onChange={(e) => setSelectedOfficerId(e.target.value)}
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
              >
                <option value="">Select Officer</option>
                {eligibleOfficersForTarget.map((o) => (
                  <option key={o.id} value={o.id}>
                    {o.full_name} {o.department_name ? `(${o.department_name})` : ''}
                  </option>
                ))}
              </select>
            </div>
            <div>
              <label className="block text-xs font-semibold text-navy mb-1">Reason / Instructions</label>
              <textarea
                rows={2}
                value={reassignNote}
                onChange={(e) => setReassignNote(e.target.value)}
                placeholder="Reason for reassignment..."
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
            </div>
            <div className="flex justify-end gap-2">
              <button
                type="button"
                onClick={() => setReassignTarget(null)}
                className="px-4 py-2 rounded-xl text-xs font-semibold border border-slate-300 text-slate-700"
              >
                Cancel
              </button>
              <button
                type="submit"
                disabled={busyCode === reassignTarget.tracking_code}
                className="px-4 py-2 rounded-xl text-xs font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
              >
                Confirm Reassignment
              </button>
            </div>
          </form>
        </div>
      )}
    </div>
  );
}
