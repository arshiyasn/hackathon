export const KUPPAM_CENTER = {
  lat: Number(import.meta.env.VITE_DEFAULT_LAT) || 12.7488,
  lng: Number(import.meta.env.VITE_DEFAULT_LNG) || 78.3422,
  zoom: Number(import.meta.env.VITE_DEFAULT_ZOOM) || 13,
};

export const CIVIC_CATEGORIES = [
  'Garbage & Sanitation',
  'Roads & Potholes',
  'Water Supply',
  'Electricity & Streetlights',
  'Drainage & Sewage',
  'Parks & Public Spaces',
  'Other Civic Issues',
];

export const CATEGORY_UPLOAD_GUIDELINES = {
  'Garbage & Sanitation':
    'Upload clear photos of garbage accumulation, overflowing dustbins, or waste dumped in public areas.',
  'Roads & Potholes':
    'Upload clear photos of potholes, broken asphalt, cave-ins, or damaged road surfaces.',
  'Water Supply':
    'Upload clear photos of leaking pipes, water overflowing, or damaged public water connections.',
  'Electricity & Streetlights':
    'Upload clear photos of non-working streetlights, damaged poles, or exposed wires from a safe distance.',
  'Drainage & Sewage':
    'Upload clear photos of blocked drains, overflowing sewage, or broken manhole covers.',
  'Parks & Public Spaces':
    'Upload clear photos of unclean public areas, broken park benches, or damaged civic amenities.',
  'Other Civic Issues':
    'Upload clear, well-lit photographs showing the exact civic issue and immediate surroundings.',
};

export const KUPPAM_WARDS = [
  'Ward 1 - Town Center',
  'Ward 2 - Old Kuppam',
  'Ward 3 - Market Area',
  'Ward 4 - Bus Stand Road',
  'Ward 5 - Railway Station',
  'Ward 6 - Gandhi Nagar',
  'Ward 7 - Palace Road',
  'Ward 8 - Temple Street',
  'Ward 9 - Vidyanagar',
  'Ward 10 - Outer Ring',
];

export const COMPLAINT_STATUSES = [
  { value: 'submitted', label: 'Submitted' },
  { value: 'ai_verified', label: 'Verified' },
  { value: 'pending_review', label: 'Pending Review' },
  { value: 'assigned', label: 'Assigned' },
  { value: 'in_progress', label: 'In Progress' },
  { value: 'resolved', label: 'Resolved' },
  { value: 'rejected', label: 'Rejected' },
  { value: 'withdrawn', label: 'Withdrawn' },
];

export const PRIORITY_OPTIONS = [
  { value: 'low', label: 'Low' },
  { value: 'medium', label: 'Medium' },
  { value: 'high', label: 'High' },
  { value: 'urgent', label: 'Urgent' },
  { value: 'critical', label: 'Critical' },
];

// Marker colours aligned with specification:
// Pending: Yellow (#EAB308), In Progress: Blue (#2563EB), Resolved: Green (#16A34A),
// Rejected: Red (#DC2626), Withdrawn: Grey (#64748B)
export const STATUS_STYLES = {
  submitted: {
    bg: 'bg-amber-50',
    text: 'text-amber-800',
    border: 'border-amber-200',
    dot: 'bg-yellow-500',
    hex: '#EAB308',
    label: 'Submitted',
  },
  ai_verified: {
    bg: 'bg-purple-50',
    text: 'text-purple-700',
    border: 'border-purple-200',
    dot: 'bg-yellow-500',
    hex: '#EAB308',
    label: 'Verified',
  },
  pending_review: {
    bg: 'bg-amber-50',
    text: 'text-amber-800',
    border: 'border-amber-200',
    dot: 'bg-yellow-500',
    hex: '#EAB308',
    label: 'Pending Review',
  },
  assigned: {
    bg: 'bg-blue-50',
    text: 'text-blue-700',
    border: 'border-blue-200',
    dot: 'bg-blue-600',
    hex: '#2563EB',
    label: 'Assigned',
  },
  in_progress: {
    bg: 'bg-blue-50',
    text: 'text-blue-700',
    border: 'border-blue-200',
    dot: 'bg-blue-600',
    hex: '#2563EB',
    label: 'In Progress',
  },
  resolved: {
    bg: 'bg-emerald-50',
    text: 'text-emerald-700',
    border: 'border-emerald-200',
    dot: 'bg-emerald-600',
    hex: '#16A34A',
    label: 'Resolved',
  },
  rejected: {
    bg: 'bg-red-50',
    text: 'text-red-700',
    border: 'border-red-200',
    dot: 'bg-red-600',
    hex: '#DC2626',
    label: 'Rejected',
  },
  withdrawn: {
    bg: 'bg-slate-100',
    text: 'text-slate-600',
    border: 'border-slate-300',
    dot: 'bg-slate-500',
    hex: '#64748B',
    label: 'Withdrawn',
  },
};

export const FEEDBACK_CATEGORIES = [
  { value: 'complaint_registration', label: 'Complaint Registration' },
  { value: 'complaint_resolution', label: 'Complaint Resolution' },
  { value: 'staff_behaviour', label: 'Staff Behaviour' },
  { value: 'officer_response', label: 'Officer Response' },
  { value: 'website_experience', label: 'Website Experience' },
  { value: 'ai_verification', label: 'AI Verification' },
  { value: 'other', label: 'Other' },
];

export const PRIORITY_STYLES = {
  low: { bg: 'bg-slate-100', text: 'text-slate-700', border: 'border-slate-200', label: 'Low' },
  normal: { bg: 'bg-blue-50', text: 'text-blue-700', border: 'border-blue-200', label: 'Normal' },
  medium: { bg: 'bg-blue-50', text: 'text-blue-700', border: 'border-blue-200', label: 'Medium' },
  high: { bg: 'bg-amber-50', text: 'text-amber-800', border: 'border-amber-200', label: 'High' },
  urgent: { bg: 'bg-orange-50', text: 'text-orange-700', border: 'border-orange-200', label: 'Urgent' },
  critical: { bg: 'bg-red-50', text: 'text-red-700', border: 'border-red-200', label: 'Critical' },
};

export const CATEGORY_COLORS = {
  'Garbage & Sanitation': '#0D9488',
  'Roads & Potholes': '#2563EB',
  'Water Supply': '#06B6D4',
  'Electricity & Streetlights': '#F59E0B',
  'Drainage & Sewage': '#7C3AED',
  'Parks & Public Spaces': '#16A34A',
  'Other Civic Issues': '#64748B',
};

export const ANDHRA_PRADESH_DISTRICTS = [
  'Alluri Sitharama Raju',
  'Anakapalli',
  'Ananthapuramu',
  'Annamayya',
  'Bapatla',
  'Chittoor',
  'Dr. B. R. Ambedkar Konaseema',
  'East Godavari',
  'Eluru',
  'Guntur',
  'Kakinada',
  'Krishna',
  'Kurnool',
  'Nandyal',
  'NTR',
  'Palnadu',
  'Parvathipuram Manyam',
  'Prakasam',
  'Sri Potti Sriramulu Nellore',
  'Sri Sathya Sai',
  'Srikakulam',
  'Tirupati',
  'Visakhapatnam',
  'Vizianagaram',
  'West Godavari',
  'YSR Kadapa',
];

export const ROLE_HOME_ROUTE = {
  citizen: '/dashboard',
  officer: '/officer',
  admin: '/admin',
  super_admin: '/super-admin',
};
