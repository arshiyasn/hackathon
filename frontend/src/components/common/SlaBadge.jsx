import { AlertTriangle, CheckCircle2, Clock, ShieldAlert } from 'lucide-react';

function formatDuration(absSeconds) {
  const hrs = Math.floor(absSeconds / 3600);
  const mins = Math.floor((absSeconds % 3600) / 60);
  if (hrs >= 48) {
    const days = Math.floor(hrs / 24);
    return `${days}d ${hrs % 24}h`;
  }
  if (hrs > 0) return `${hrs}h ${mins}m`;
  return `${Math.max(1, mins)}m`;
}

export function SlaBadge({ complaint, compact = false }) {
  if (!complaint) return null;
  const size = compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-xs';

  if (complaint.status === 'resolved') {
    if (compact) return null;
    const within2d = complaint.resolved_within_2_days;
    return (
      <span
        className={`inline-flex items-center gap-1 rounded-full font-semibold border ${
          within2d
            ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
            : 'bg-slate-100 text-slate-700 border-slate-200'
        } ${size}`}
      >
        <CheckCircle2 className="w-3 h-3 shrink-0" />
        {within2d ? 'Resolved within 2 days' : 'Resolved'}
      </span>
    );
  }

  if (['rejected', 'withdrawn'].includes(complaint.status)) return null;
  if (!complaint.sla_deadline_at) return null;

  const rem = complaint.sla_remaining_seconds;
  const stage = complaint.sla_stage || complaint.sla_status;
  const breached = Boolean(complaint.is_sla_breached) || stage === 'breached';
  const approaching = Boolean(complaint.is_approaching_breach) || stage === 'approaching_breach';
  const unack24 = Boolean(complaint.is_unacknowledged) || stage === 'unacknowledged';
  const awaitingAck = Boolean(complaint.is_awaiting_acknowledgement) && !complaint.acknowledged_at;
  const overdue = Boolean(complaint.is_overdue) || (typeof rem === 'number' && rem < 0);

  if (breached) {
    return (
      <span className={`inline-flex items-center gap-1 rounded-full font-semibold bg-red-100 text-red-800 border border-red-300 ${size}`}>
        <ShieldAlert className="w-3 h-3 shrink-0" />
        SLA Breached
        {typeof rem === 'number' && rem < 0 ? ` · ${formatDuration(Math.abs(rem))} over` : ''}
      </span>
    );
  }

  if (approaching || overdue) {
    return (
      <span className={`inline-flex items-center gap-1 rounded-full font-semibold bg-orange-100 text-orange-800 border border-orange-300 ${size}`}>
        <AlertTriangle className="w-3 h-3 shrink-0" />
        Approaching SLA Breach
        {typeof rem === 'number' && rem > 0 ? ` · ${formatDuration(rem)} left` : ''}
      </span>
    );
  }

  if (unack24) {
    return (
      <span className={`inline-flex items-center gap-1 rounded-full font-semibold bg-red-50 text-red-700 border border-red-200 ${size}`}>
        <AlertTriangle className="w-3 h-3 shrink-0" />
        Unacknowledged (24h+)
      </span>
    );
  }

  if (awaitingAck && !compact) {
    return (
      <span className={`inline-flex items-center gap-1 rounded-full font-semibold bg-amber-50 text-amber-800 border border-amber-200 ${size}`}>
        <Clock className="w-3 h-3 shrink-0" />
        Awaiting Ack · {typeof rem === 'number' ? `${formatDuration(rem)} left` : 'Active'}
      </span>
    );
  }

  const urgentSoon = typeof rem === 'number' && rem <= 12 * 3600;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold border ${
        urgentSoon
          ? 'bg-amber-50 text-amber-800 border-amber-200'
          : 'bg-slate-100 text-slate-700 border-slate-200'
      } ${size}`}
    >
      <Clock className="w-3 h-3 shrink-0" />
      {typeof rem === 'number' ? `${formatDuration(rem)} left` : 'Active'}
    </span>
  );
}
