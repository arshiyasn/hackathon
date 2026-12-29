import { PRIORITY_STYLES, STATUS_STYLES } from '../../utils/constants';

export function StatusBadge({ status }) {
  const style = STATUS_STYLES[status] || STATUS_STYLES.submitted;
  return (
    <span
      className={`inline-flex items-center gap-1.5 px-2.5 py-1 rounded-full text-xs font-semibold border whitespace-nowrap ${style.bg} ${style.text} ${style.border}`}
    >
      <span className={`w-1.5 h-1.5 rounded-full ${style.dot}`} />
      {style.label}
    </span>
  );
}

export function PriorityBadge({ priority }) {
  const style = PRIORITY_STYLES[priority] || PRIORITY_STYLES.medium;
  return (
    <span
      className={`inline-flex items-center px-2.5 py-0.5 rounded-md text-xs font-semibold border whitespace-nowrap ${style.bg} ${style.text} ${style.border}`}
    >
      {style.label}
    </span>
  );
}
