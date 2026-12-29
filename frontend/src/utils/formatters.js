export function formatDate(isoString) {
  if (!isoString) return '—';
  const normalized = isoString.endsWith('Z') || isoString.includes('+') ? isoString : `${isoString}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleDateString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
  });
}

export function formatDateTime(isoString) {
  if (!isoString) return '—';
  const normalized = isoString.endsWith('Z') || isoString.includes('+') ? isoString : `${isoString}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return isoString;
  return date.toLocaleString('en-IN', {
    day: '2-digit',
    month: 'short',
    year: 'numeric',
    hour: '2-digit',
    minute: '2-digit',
  });
}

export function formatRelativeTime(isoString) {
  if (!isoString) return '—';
  const normalized = isoString.endsWith('Z') || isoString.includes('+') ? isoString : `${isoString}Z`;
  const date = new Date(normalized);
  if (Number.isNaN(date.getTime())) return isoString;
  const diffSec = Math.floor((Date.now() - date.getTime()) / 1000);
  if (diffSec < 60) return 'Just now';
  if (diffSec < 3600) return `${Math.floor(diffSec / 60)}m ago`;
  if (diffSec < 86400) return `${Math.floor(diffSec / 3600)}h ago`;
  if (diffSec < 604800) return `${Math.floor(diffSec / 86400)}d ago`;
  return formatDate(isoString);
}

export function extractWardLabel(addressLabel) {
  if (!addressLabel) return null;
  const match = addressLabel.match(/Ward\s*\d+/i);
  return match ? match[0].replace(/\s+/g, ' ').replace(/^ward/i, 'Ward') : null;
}

export function extractErrorMessage(error, fallback = 'Something went wrong. Please try again.') {
  if (!error) return fallback;
  if (error.response?.data?.error) {
    const details = error.response.data.details;
    if (details && typeof details === 'object') {
      const detailText = Object.entries(details)
        .map(([field, msgs]) => `${field}: ${Array.isArray(msgs) ? msgs.join(', ') : msgs}`)
        .join(' | ');
      return `${error.response.data.error} (${detailText})`;
    }
    return error.response.data.error;
  }
  if (error.code === 'ERR_NETWORK' || error.message === 'Network Error') {
    return 'Unable to reach the CivicFix AI server. Please check that the Flask backend is running.';
  }
  return error.message || fallback;
}

export function exportComplaintsToCsv(complaints, filename = 'civicfix-complaints.csv') {
  const headers = [
    'Tracking Code',
    'Title',
    'Category',
    'Status',
    'Priority',
    'Department',
    'Location',
    'Latitude',
    'Longitude',
    'AI Verified',
    'AI Confidence (%)',
    'Created At',
    'Resolved At',
  ];
  const escape = (val) => {
    const str = val == null ? '' : String(val);
    return `"${str.replace(/"/g, '""')}"`;
  };
  const rows = complaints.map((c) => [
    c.tracking_code,
    c.title,
    c.category,
    c.status,
    c.priority,
    c.department_name || 'Unassigned',
    c.address_label || '',
    c.latitude,
    c.longitude,
    c.ai_verification?.is_verified ? 'Yes' : 'No',
    c.ai_verification?.confidence_percent ?? '',
    c.created_at || '',
    c.resolved_at || '',
  ]);
  const csv = [headers.map(escape).join(','), ...rows.map((r) => r.map(escape).join(','))].join('\n');
  const blob = new Blob([csv], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement('a');
  link.href = url;
  link.setAttribute('download', filename);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
}
