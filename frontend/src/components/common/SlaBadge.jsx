import { AlertTriangle, Clock, ShieldAlert } from 'lucide-react';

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
  if (!complaint?.sla_deadline_at) return null;
  if (['resolved', 'rejected', 'withdrawn'].includes(complaint.status)) return null;

  const rem = complaint.sla_remaining_seconds;
  const overdue = Boolean(complaint.is_overdue) || (typeof rem === 'number' && rem < 0);
  const escalated = Boolean(complaint.is_escalated);

  if (overdue) {
    return (
      <span
        className={`inline-flex items-center gap-1 rounded-full font-semibold bg-red-100 text-red-800 border border-red-200 ${
          compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-xs'
        }`}
      >
        {escalated ? (
          <ShieldAlert className="w-3 h-3 shrink-0" />
        ) : (
          <AlertTriangle className="w-3 h-3 shrink-0" />
        )}
        Overdue {typeof rem === 'number' ? formatDuration(Math.abs(rem)) : ''}
        {escalated ? ` · L${complaint.escalation_level || 1}` : ''}
      </span>
    );
  }

  const urgentSoon = typeof rem === 'number' && rem <= 6 * 3600;
  return (
    <span
      className={`inline-flex items-center gap-1 rounded-full font-semibold border ${
        urgentSoon
          ? 'bg-amber-50 text-amber-800 border-amber-200'
          : 'bg-slate-100 text-slate-700 border-slate-200'
      } ${compact ? 'px-2 py-0.5 text-[10px]' : 'px-2.5 py-1 text-xs'}`}
    >
      <Clock className="w-3 h-3 shrink-0" />
      SLA: {typeof rem === 'number' ? `${formatDuration(rem)} left` : 'Active'}
    </span>
  );
}
