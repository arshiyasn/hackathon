import { CheckCircle2, Clock } from 'lucide-react';
import { STATUS_STYLES } from '../../utils/constants';
import { formatDateTime } from '../../utils/formatters';

export function ComplaintTimeline({ history = [] }) {
  if (!history || history.length === 0) {
    return (
      <p className="text-sm text-slate-500">No status history entries recorded yet.</p>
    );
  }

  return (
    <ol className="relative border-l-2 border-slate-200 ml-3 space-y-6">
      {history.map((entry, idx) => {
        const style = STATUS_STYLES[entry.status] || STATUS_STYLES.submitted;
        const isLast = idx === history.length - 1;
        return (
          <li key={entry.id || idx} className="pl-6 relative">
            <span
              className={`absolute -left-[11px] top-0.5 w-5 h-5 rounded-full flex items-center justify-center ring-4 ring-white ${
                isLast ? 'bg-civic-teal text-white' : 'bg-emerald-600 text-white'
              }`}
            >
              {isLast ? <Clock className="w-3 h-3" /> : <CheckCircle2 className="w-3 h-3" />}
            </span>
            <div className="flex flex-wrap items-center gap-2">
              <span className="font-heading font-semibold text-sm text-navy">{style.label}</span>
              <span className="text-xs text-slate-400">{formatDateTime(entry.created_at)}</span>
            </div>
            {entry.note && <p className="text-sm text-slate-600 mt-0.5">{entry.note}</p>}
            {entry.changed_by_name && (
              <p className="text-xs text-slate-400 mt-0.5">By {entry.changed_by_name}</p>
            )}
          </li>
        );
      })}
    </ol>
  );
}
