import { useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  ArrowRight,
  Check,
  CheckCircle2,
  ClipboardCheck,
  Crosshair,
  FileText,
  Loader2,
  MapPin,
  Sparkles,
  ThumbsUp,
  Upload,
  X,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { LocationPickerMap } from '../../components/maps/LocationPickerMap';
import { AIVerificationPanel } from '../../components/complaints/AIVerificationPanel';
import { VoiceInputButton } from '../../components/common/VoiceInputButton';
import { ErrorBanner } from '../../components/common/States';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { complaintService } from '../../services/complaintService';
import { platformService } from '../../services/platformService';
import { regionService } from '../../services/regionService';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import {
  CATEGORY_UPLOAD_GUIDELINES,
  CIVIC_CATEGORIES,
  KUPPAM_CENTER,
  KUPPAM_WARDS,
  PRIORITY_OPTIONS,
} from '../../utils/constants';
import { extractErrorMessage } from '../../utils/formatters';

const STEPS = [
  { id: 1, title: 'Details', icon: FileText },
  { id: 2, title: 'Location', icon: MapPin },
  { id: 3, title: 'Photos', icon: Upload },
  { id: 4, title: 'Review', icon: ClipboardCheck },
];

export function ReportComplaintPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [step, setStep] = useState(1);
  const [error, setError] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [uploadProgress, setUploadProgress] = useState(0);
  const [submittedComplaint, setSubmittedComplaint] = useState(null);
  const [categories, setCategories] = useState([]);
  const [muniWards, setMuniWards] = useState([]);
  const [homeMuni, setHomeMuni] = useState(null);
  const [regionCheck, setRegionCheck] = useState({ status: 'idle', allowed: true, message: '' });
  const [detectingGps, setDetectingGps] = useState(false);
  const [geocoding, setGeocoding] = useState(false);
  const [resolvedAddress, setResolvedAddress] = useState('');
  const [assisting, setAssisting] = useState(false);
  const [aiSuggestion, setAiSuggestion] = useState(null);
  const [checkingDupes, setCheckingDupes] = useState(false);
  const [similarMatches, setSimilarMatches] = useState(null);
  const [supportedIds, setSupportedIds] = useState({});

  const [form, setForm] = useState({
    title: '',
    category: '',
    description: '',
    priority: '',
    ward: user?.ward_name || KUPPAM_WARDS[0],
    landmark: '',
    latitude: user?.home_latitude || KUPPAM_CENTER.lat,
    longitude: user?.home_longitude || KUPPAM_CENTER.lng,
    locationConfirmed: false,
  });

  const [imageFiles, setImageFiles] = useState([]);
  const [imagePreviews, setImagePreviews] = useState([]);

  useEffect(() => {
    platformService
      .getPublicCategories()
      .then((rows) => {
        if (rows?.length) setCategories(rows);
      })
      .catch(() => {});
  }, []);

  useEffect(() => {
    if (!user?.municipality_id) return;
    regionService
      .getMunicipalityWards(user.municipality_id)
      .then((res) => {
        if (res?.municipality) {
          setHomeMuni(res.municipality);
          setForm((prev) => ({
            ...prev,
            latitude: user.home_latitude || res.municipality.center_lat,
            longitude: user.home_longitude || res.municipality.center_lng,
          }));
        }
        if (res?.wards?.length) {
          setMuniWards(res.wards.map((w) => w.name));
          if (!user?.ward_name) {
            setForm((prev) => ({ ...prev, ward: res.wards[0].name }));
          }
        }
      })
      .catch(() => {});
  }, [user?.municipality_id, user?.home_latitude, user?.home_longitude, user?.ward_name]);

  const checkRegionBoundary = async (lat, lng) => {
    setRegionCheck((prev) => ({ ...prev, status: 'checking' }));
    try {
      const check = await regionService.validateLocation({
        latitude: lat,
        longitude: lng,
        ward: form.ward,
        address_label: form.landmark,
      });
      setRegionCheck({
        status: check.allowed ? 'valid' : 'blocked',
        allowed: Boolean(check.allowed),
        message: check.message,
      });
      return check;
    } catch (err) {
      const msg = extractErrorMessage(err, 'Unable to validate region boundary.');
      setRegionCheck({ status: 'blocked', allowed: false, message: msg });
      return { allowed: false, message: msg };
    }
  };

  useEffect(() => {
    return () => {
      imagePreviews.forEach((p) => URL.revokeObjectURL(p.url));
    };
  }, [imagePreviews]);

  const categoryOptions =
    categories.length > 0 ? categories.map((c) => c.name) : CIVIC_CATEGORIES;

  const selectedCategoryMeta = categories.find((c) => c.name === form.category);
  const uploadGuidance =
    selectedCategoryMeta?.upload_guidelines ||
    CATEGORY_UPLOAD_GUIDELINES[form.category] ||
    'Select a category to see specific photograph guidelines.';

  const runReverseGeocode = async (lat, lng) => {
    setGeocoding(true);
    try {
      const geo = await platformService.reverseGeocode(lat, lng);
      setResolvedAddress(geo.display_name || '');
      if (geo.available && geo.display_name) {
        setForm((prev) => ({
          ...prev,
          landmark: prev.landmark || geo.display_name.slice(0, 180),
          locationConfirmed: true,
        }));
      }
    } catch {
      setResolvedAddress(`GPS (${lat.toFixed(5)}, ${lng.toFixed(5)})`);
    } finally {
      setGeocoding(false);
    }
  };

  const handleMapPick = (lat, lng) => {
    setForm((prev) => ({
      ...prev,
      latitude: lat,
      longitude: lng,
      locationConfirmed: true,
    }));
    runReverseGeocode(lat, lng);
    checkRegionBoundary(lat, lng);
  };

  const handleDetectLocation = () => {
    if (!navigator.geolocation) {
      toast.error('Browser geolocation is unavailable. Enter the address or pin the map manually.');
      return;
    }
    setDetectingGps(true);
    navigator.geolocation.getCurrentPosition(
      async (pos) => {
        const lat = Number(pos.coords.latitude.toFixed(6));
        const lng = Number(pos.coords.longitude.toFixed(6));
        setForm((prev) => ({
          ...prev,
          latitude: lat,
          longitude: lng,
          locationConfirmed: true,
        }));
        await Promise.all([runReverseGeocode(lat, lng), checkRegionBoundary(lat, lng)]);
        setDetectingGps(false);
        toast.success('Current GPS location detected and verified.');
      },
      () => {
        setDetectingGps(false);
        toast.error(
          'Location permission denied or unavailable. Please enter the address or click the map manually.'
        );
      },
      { enableHighAccuracy: true, timeout: 10000 }
    );
  };

  const handleFileChange = (e) => {
    const incoming = Array.from(e.target.files || []);
    if (incoming.length === 0) return;
    setError('');
    const validFiles = [];
    const validPreviews = [];

    for (const file of incoming) {
      if (!['image/jpeg', 'image/png', 'image/webp'].includes(file.type)) {
        setError(`Unsupported file "${file.name}". Only JPG, JPEG, PNG, or WEBP are allowed.`);
        continue;
      }
      if (file.size > 10 * 1024 * 1024) {
        setError(`"${file.name}" exceeds the 10 MB limit.`);
        continue;
      }
      validFiles.push(file);
      validPreviews.push({ name: file.name, size: file.size, url: URL.createObjectURL(file) });
    }

    if (imageFiles.length + validFiles.length > 5) {
      validPreviews.forEach((p) => URL.revokeObjectURL(p.url));
      setError('You can attach at most 5 photographs per complaint.');
      return;
    }

    setImageFiles((prev) => [...prev, ...validFiles]);
    setImagePreviews((prev) => [...prev, ...validPreviews]);
  };

  const removeImage = (idx) => {
    URL.revokeObjectURL(imagePreviews[idx].url);
    setImageFiles((prev) => prev.filter((_, i) => i !== idx));
    setImagePreviews((prev) => prev.filter((_, i) => i !== idx));
  };

  const validateStep = (targetStep) => {
    setError('');
    if (targetStep === 1) {
      if (!form.category) {
        setError('Please select a grievance category.');
        return false;
      }
      if (form.title.trim().length < 3) {
        setError('Please enter a short complaint title (at least 3 characters).');
        return false;
      }
      if (form.description.trim().length < 10) {
        setError('Please provide a clear description (at least 10 characters).');
        return false;
      }
    }
    if (targetStep === 2) {
      if (!form.latitude || !form.longitude) {
        setError('Please detect or select the issue location.');
        return false;
      }
      if (!form.ward && !form.landmark.trim()) {
        setError('Please specify a ward or manual address/landmark.');
        return false;
      }
    }
    return true;
  };

  const nextStep = async () => {
    if (step === 2) {
      const check = await checkRegionBoundary(form.latitude, form.longitude);
      if (!check.allowed) {
        setError(check.message || 'Location is outside your registered service region.');
        return;
      }
    }
    if (validateStep(step)) {
      setStep((s) => Math.min(4, s + 1));
    }
  };

  const handleSubmit = async () => {
    if (!validateStep(1) || !validateStep(2)) return;
    const check = await checkRegionBoundary(form.latitude, form.longitude);
    if (!check.allowed) {
      setError(check.message || 'Submission blocked: outside your registered service region.');
      return;
    }
    setSubmitting(true);
    setUploadProgress(0);
    setError('');
    const addressLabel = [form.landmark.trim(), form.ward].filter(Boolean).join(', ');

    try {
      const res = await complaintService.submit(
        {
          title: form.title.trim(),
          category: form.category,
          description: form.description.trim(),
          latitude: form.latitude,
          longitude: form.longitude,
          ward: form.ward,
          address_label: addressLabel || form.ward,
          priority: form.priority || null,
        },
        imageFiles,
        (pct) => setUploadProgress(pct)
      );
      setSubmittedComplaint(res.complaint);
      toast.success(`Complaint ${res.complaint.tracking_code} submitted!`);
    } catch (err) {
      setError(extractErrorMessage(err, 'Failed to submit complaint.'));
    } finally {
      setSubmitting(false);
    }
  };

  if (submittedComplaint) {
    return (
      <DashboardLayout
        title="AI Verification Result"
        subtitle={`Tracking ID: ${submittedComplaint.tracking_code}`}
        navItems={CITIZEN_NAV_ITEMS}
      >
        <div className="space-y-6">
          <div className="bg-white rounded-card border border-civic-border shadow-card p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-4">
            <div className="flex items-center gap-4">
              <div className="w-12 h-12 rounded-2xl bg-emerald-100 text-emerald-700 flex items-center justify-center shrink-0">
                <CheckCircle2 className="w-7 h-7" />
              </div>
              <div>
                <div className="text-xs font-semibold uppercase text-slate-500">
                  Generated Tracking ID
                </div>
                <div className="font-mono text-2xl font-extrabold text-civic-teal">
                  #{submittedComplaint.tracking_code}
                </div>
                <div className="text-sm text-slate-600">{submittedComplaint.title}</div>
              </div>
            </div>
            <div className="flex flex-wrap gap-2">
              <Link
                to={`/complaints/${submittedComplaint.tracking_code}`}
                className="px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-purple hover:opacity-95"
              >
                Track Complaint
              </Link>
              <Link
                to="/dashboard"
                className="px-4 py-2.5 rounded-xl text-sm font-semibold text-navy border border-slate-300 bg-white hover:bg-slate-50"
              >
                Back to Dashboard
              </Link>
            </div>
          </div>

          <AIVerificationPanel
            verification={submittedComplaint.ai_verification}
            imageUrl={submittedComplaint.image_url}
            title={submittedComplaint.title}
          />
        </div>
      </DashboardLayout>
    );
  }

  return (
    <DashboardLayout
      title="Report a Complaint"
      subtitle="Submit a Kuppam civic grievance with GPS location and multiple photos"
      navItems={CITIZEN_NAV_ITEMS}
    >
      <div className="max-w-4xl mx-auto space-y-6">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-4 sm:p-6">
          <div className="flex items-center justify-between">
            {STEPS.map((s, idx) => {
              const done = step > s.id;
              const active = step === s.id;
              const Icon = s.icon;
              return (
                <div key={s.id} className="flex items-center flex-1 last:flex-none">
                  <button
                    type="button"
                    onClick={() => (s.id < step ? setStep(s.id) : null)}
                    className="flex flex-col sm:flex-row items-center gap-2 group"
                  >
                    <div
                      className={`w-9 h-9 rounded-full flex items-center justify-center text-sm font-bold transition-colors ${
                        done
                          ? 'bg-emerald-600 text-white'
                          : active
                            ? 'bg-civic-teal text-white ring-4 ring-teal-100'
                            : 'bg-slate-100 text-slate-400'
                      }`}
                    >
                      {done ? <Check className="w-4 h-4" /> : <Icon className="w-4 h-4" />}
                    </div>
                    <span
                      className={`text-xs sm:text-sm font-semibold ${
                        active ? 'text-navy' : done ? 'text-emerald-700' : 'text-slate-400'
                      }`}
                    >
                      {s.title}
                    </span>
                  </button>
                  {idx < STEPS.length - 1 && (
                    <div
                      className={`flex-1 h-0.5 mx-2 sm:mx-4 rounded ${
                        step > s.id ? 'bg-emerald-500' : 'bg-slate-200'
                      }`}
                    />
                  )}
                </div>
              );
            })}
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5">
          {step === 1 && (
            <div className="space-y-4">
              <h2 className="font-heading text-lg font-bold text-navy">1. Complaint Details</h2>

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-navy mb-1">
                    Category <span className="text-red-500">*</span>
                  </label>
                  <select
                    value={form.category}
                    onChange={(e) => setForm({ ...form, category: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  >
                    <option value="">Select category</option>
                    {categoryOptions.map((c) => (
                      <option key={c} value={c}>{c}</option>
                    ))}
                  </select>
                </div>

                <div>
                  <label className="block text-sm font-medium text-navy mb-1">
                    Priority (Optional — rule-based AI suggestion)
                  </label>
                  <select
                    value={form.priority}
                    onChange={(e) => setForm({ ...form, priority: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  >
                    <option value="">Auto-detect priority</option>
                    {PRIORITY_OPTIONS.map((p) => (
                      <option key={p.value} value={p.value}>{p.label}</option>
                    ))}
                  </select>
                </div>
              </div>

              <div
                className={`rounded-xl border p-3.5 text-xs transition-colors ${
                  form.category
                    ? 'bg-teal-50 border-teal-200 text-teal-950'
                    : 'bg-slate-50 border-slate-200 text-slate-600'
                }`}
              >
                <div
                  className={`font-semibold mb-0.5 ${
                    form.category ? 'text-civic-teal' : 'text-navy'
                  }`}
                >
                  {form.category
                    ? `Photo Upload Guidelines: ${form.category}`
                    : 'Photo Upload Guidelines'}
                </div>
                <p>{uploadGuidance}</p>
              </div>

              <div>
                <label className="block text-sm font-medium text-navy mb-1">
                  Title <span className="text-red-500">*</span>
                </label>
                <input
                  type="text"
                  value={form.title}
                  onChange={(e) => setForm({ ...form, title: e.target.value })}
                  placeholder="e.g. Overflowing garbage heap near Bus Stand entrance"
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                />
              </div>

              <div>
                <div className="flex flex-wrap items-center justify-between gap-2 mb-1">
                  <label className="block text-sm font-medium text-navy">
                    Description <span className="text-red-500">*</span>
                  </label>
                  <VoiceInputButton
                    onTranscript={(spoken) =>
                      setForm((prev) => ({
                        ...prev,
                        description: prev.description ? `${prev.description} ${spoken}` : spoken,
                      }))
                    }
                  />
                </div>
                <textarea
                  rows={5}
                  value={form.description}
                  onChange={(e) => setForm({ ...form, description: e.target.value })}
                  placeholder="Describe the issue clearly, duration, and any safety hazards..."
                  className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                />
                <div className="flex flex-wrap items-center justify-between gap-2 mt-2">
                  <div className="text-xs text-slate-400">
                    Minimum 10 characters ({form.description.trim().length}/10)
                  </div>
                  <button
                    type="button"
                    disabled={assisting || `${form.title} ${form.description}`.trim().length < 5}
                    onClick={async () => {
                      setAssisting(true);
                      setError('');
                      try {
                        const res = await platformService.aiAssist({
                          title: form.title,
                          description: form.description,
                          latitude: form.latitude,
                          longitude: form.longitude,
                        });
                        setAiSuggestion(res);
                      } catch (err) {
                        setError(extractErrorMessage(err, 'Unable to run AI assistant.'));
                      } finally {
                        setAssisting(false);
                      }
                    }}
                    className="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded-lg text-xs font-semibold bg-purple-50 text-civic-purple border border-purple-200 hover:bg-purple-100 disabled:opacity-50"
                  >
                    {assisting ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <Sparkles className="w-3.5 h-3.5" />}
                    Analyze with AI Assistant
                  </button>
                </div>

                {aiSuggestion && (
                  <div className="mt-3 rounded-xl bg-purple-50/70 border border-purple-200 p-4 space-y-2.5 text-xs">
                    <div className="flex flex-wrap items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-heading font-bold text-civic-purple text-sm">
                        <Sparkles className="w-4 h-4" />
                        AI Assistant Suggestions (Editable — never auto-submitted)
                      </span>
                      <button
                        type="button"
                        onClick={() => {
                          setForm((prev) => ({
                            ...prev,
                            category: aiSuggestion.suggested_category || prev.category,
                            title: prev.title.trim() ? prev.title : aiSuggestion.suggested_title || prev.title,
                            priority: aiSuggestion.suggested_priority || prev.priority,
                          }));
                          toast.success('AI suggestions applied. Review and edit freely.');
                        }}
                        className="px-3 py-1 rounded-lg bg-civic-purple text-white font-semibold hover:opacity-95"
                      >
                        Apply AI Suggestions
                      </button>
                    </div>
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-2 text-slate-700">
                      <div><strong>Category:</strong> {aiSuggestion.suggested_category} ({Math.round((aiSuggestion.category_confidence || 0) * 100)}%)</div>
                      <div><strong>Department:</strong> {aiSuggestion.recommended_department_name}</div>
                      <div><strong>Suggested Title:</strong> {aiSuggestion.suggested_title}</div>
                      <div><strong>Urgency:</strong> <span className="uppercase font-bold text-navy">{aiSuggestion.suggested_priority}</span> (Est. SLA: {aiSuggestion.estimated_sla_hours}h)</div>
                    </div>
                    {aiSuggestion.keywords?.length > 0 && (
                      <div className="flex flex-wrap gap-1.5">
                        {aiSuggestion.keywords.map((kw) => (
                          <span key={kw} className="px-2 py-0.5 rounded-full bg-white border border-purple-200 text-purple-800 font-medium">
                            #{kw}
                          </span>
                        ))}
                      </div>
                    )}
                    <div className="text-slate-600">
                      <strong>Tip:</strong> {aiSuggestion.additional_info_suggestion}
                    </div>
                    <div className="text-slate-600">
                      <strong>Photo Guidance:</strong> {aiSuggestion.photo_guidance}
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div className="flex flex-wrap items-center justify-between gap-2">
                <div>
                  <h2 className="font-heading text-lg font-bold text-navy">
                    2. Location Selection (GPS or Manual)
                  </h2>
                  <p className="text-xs text-slate-500">
                    Location is captured once on demand — we never track citizens continuously.
                  </p>
                </div>
                <button
                  type="button"
                  disabled={detectingGps}
                  onClick={handleDetectLocation}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold bg-civic-teal text-white hover:bg-civic-teal-dark disabled:opacity-60"
                >
                  {detectingGps ? (
                    <Loader2 className="w-3.5 h-3.5 animate-spin" />
                  ) : (
                    <Crosshair className="w-3.5 h-3.5" />
                  )}
                  {detectingGps ? 'Detecting...' : 'Detect My Current Location'}
                </button>
              </div>

              {homeMuni && (
                <div className="rounded-xl bg-slate-50 border border-slate-200 px-3.5 py-2.5 text-xs flex flex-wrap items-center justify-between gap-2">
                  <span>
                    <strong className="text-navy">Authorized Jurisdiction:</strong>{' '}
                    <span className="text-civic-teal font-semibold">{homeMuni.name}</span>
                    {homeMuni.district ? ` · ${homeMuni.district} District` : ''}
                  </span>
                  {regionCheck.status === 'valid' && (
                    <span className="text-emerald-700 font-semibold">✓ Inside Authorized Jurisdiction</span>
                  )}
                  {regionCheck.status === 'blocked' && (
                    <span className="text-red-700 font-semibold">✕ Outside Authorized Jurisdiction</span>
                  )}
                </div>
              )}

              {regionCheck.status === 'blocked' && (
                <div className="rounded-xl bg-red-50 border border-red-200 px-3.5 py-2.5 text-xs text-red-800">
                  {regionCheck.message}
                </div>
              )}

              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
                <div>
                  <label className="block text-sm font-medium text-navy mb-1">Ward</label>
                  <select
                    value={form.ward}
                    onChange={(e) => setForm({ ...form, ward: e.target.value })}
                    className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  >
                    {(muniWards.length > 0 ? muniWards : KUPPAM_WARDS).map((w) => (
                      <option key={w} value={w}>{w}</option>
                    ))}
                  </select>
                </div>
                <div>
                  <label className="block text-sm font-medium text-navy mb-1">
                    Manual Address / Street / Landmark
                  </label>
                  <input
                    type="text"
                    value={form.landmark}
                    onChange={(e) => setForm({ ...form, landmark: e.target.value })}
                    placeholder="e.g. Near Municipal High School Gate"
                    className="w-full rounded-xl border border-slate-300 px-3.5 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                </div>
              </div>

              <div>
                <p className="text-xs text-slate-500 mb-2">
                  Click the map or drag the pin to adjust the exact grievance location (this picker
                  shows only your own pin):
                </p>
                <LocationPickerMap
                  latitude={form.latitude}
                  longitude={form.longitude}
                  onChange={handleMapPick}
                  height="320px"
                />
              </div>

              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 text-xs space-y-1">
                <div className="flex flex-wrap items-center justify-between gap-2">
                  <span className="font-semibold text-navy">Selected Location Preview</span>
                  <span className="font-mono text-slate-600">
                    {form.latitude}, {form.longitude}
                  </span>
                </div>
                {geocoding ? (
                  <p className="text-slate-500">Resolving readable address...</p>
                ) : (
                  <p className="text-slate-700">
                    {resolvedAddress || [form.landmark.trim(), form.ward].filter(Boolean).join(', ')}
                  </p>
                )}
              </div>

              <div className="pt-1 space-y-3">
                <button
                  type="button"
                  disabled={checkingDupes}
                  onClick={async () => {
                    setCheckingDupes(true);
                    try {
                      const res = await platformService.checkPreSubmitDuplicates({
                        category: form.category,
                        title: form.title,
                        description: form.description,
                        latitude: form.latitude,
                        longitude: form.longitude,
                      });
                      setSimilarMatches(res);
                    } catch (err) {
                      setError(extractErrorMessage(err, 'Unable to check nearby duplicates.'));
                    } finally {
                      setCheckingDupes(false);
                    }
                  }}
                  className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-xs font-semibold border border-amber-300 bg-amber-50 text-amber-900 hover:bg-amber-100 disabled:opacity-60"
                >
                  {checkingDupes ? <Loader2 className="w-3.5 h-3.5 animate-spin" /> : <AlertTriangle className="w-3.5 h-3.5" />}
                  Check for Nearby Similar Complaints
                </button>

                {similarMatches && (
                  similarMatches.has_similar ? (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 space-y-2.5 text-xs">
                      <div className="font-semibold text-amber-900">
                        {similarMatches.matches.length} similar nearby report(s) found within {similarMatches.radius_meters}m. You can support an existing report or continue submitting yours.
                      </div>
                      <div className="space-y-2">
                        {similarMatches.matches.map((m) => (
                          <div key={m.id} className="bg-white rounded-lg border border-amber-200 p-3 flex flex-wrap items-center justify-between gap-2">
                            <div className="space-y-0.5 min-w-0">
                              <div className="font-mono font-bold text-civic-teal">#{m.tracking_code} · <span className="font-sans text-navy">{m.title}</span></div>
                              <div className="text-slate-600">{m.category} · {m.status.replace('_', ' ')} · {m.approximate_location} ({m.distance_meters}m away)</div>
                            </div>
                            <button
                              type="button"
                              disabled={Boolean(supportedIds[m.id])}
                              onClick={async () => {
                                try {
                                  const res = await complaintService.support(m.id);
                                  setSupportedIds((prev) => ({ ...prev, [m.id]: res.support_count }));
                                  toast.success(res.message);
                                } catch (err) {
                                  toast.error(extractErrorMessage(err));
                                }
                              }}
                              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-civic-teal text-white hover:bg-civic-teal-dark disabled:opacity-60"
                            >
                              <ThumbsUp className="w-3.5 h-3.5" />
                              {supportedIds[m.id] ? `Supported (${supportedIds[m.id]})` : `Support Existing (${m.support_count || 0})`}
                            </button>
                          </div>
                        ))}
                      </div>
                    </div>
                  ) : (
                    <div className="rounded-xl bg-emerald-50 border border-emerald-200 px-3.5 py-2.5 text-xs text-emerald-800">
                      No similar complaints found within {similarMatches.radius_meters}m of this location.
                    </div>
                  )
                )}
              </div>
            </div>
          )}

          {step === 3 && (
            <div className="space-y-4">
              <h2 className="font-heading text-lg font-bold text-navy">
                3. Photograph Evidence (Up to 5 Photos)
              </h2>

              <p className="text-xs text-slate-600">
                Attach clear evidence photographs relevant to{' '}
                <span className="font-semibold text-navy">{form.category || 'your complaint'}</span>
                {' '}following the guidelines shown in Step 1.
              </p>

              <label className="block border-2 border-dashed border-slate-300 rounded-2xl p-8 text-center cursor-pointer hover:border-civic-teal hover:bg-teal-50/30 transition-colors">
                <Upload className="w-9 h-9 text-civic-teal mx-auto mb-2" />
                <div className="font-heading font-semibold text-navy">
                  Click to add one or more photos ({imageFiles.length}/5)
                </div>
                <div className="text-xs text-slate-500 mt-1">
                  JPG, JPEG, PNG, or WEBP (max 10 MB per photo)
                </div>
                <input
                  type="file"
                  multiple
                  accept="image/jpeg,image/png,image/webp"
                  onChange={handleFileChange}
                  className="hidden"
                />
              </label>

              {imagePreviews.length > 0 && (
                <div className="grid grid-cols-2 sm:grid-cols-3 gap-3">
                  {imagePreviews.map((p, idx) => (
                    <div
                      key={p.url}
                      className="relative rounded-xl overflow-hidden border border-slate-200 bg-slate-100 p-1.5"
                    >
                      <button
                        type="button"
                        onClick={() => removeImage(idx)}
                        className="absolute top-2.5 right-2.5 w-7 h-7 rounded-full bg-navy/80 text-white flex items-center justify-center hover:bg-navy"
                        aria-label={`Remove ${p.name}`}
                      >
                        <X className="w-3.5 h-3.5" />
                      </button>
                      <img
                        src={p.url}
                        alt={p.name}
                        className="h-32 w-full object-contain rounded-lg"
                      />
                      <div className="text-[11px] text-slate-600 truncate px-1 pt-1">
                        {p.name} ({(p.size / 1024).toFixed(0)} KB)
                      </div>
                    </div>
                  ))}
                </div>
              )}
            </div>
          )}

          {step === 4 && (
            <div className="space-y-4">
              <h2 className="font-heading text-lg font-bold text-navy">4. Review & Submit</h2>
              <div className="grid grid-cols-1 sm:grid-cols-2 gap-4 text-sm">
                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-1.5">
                  <div className="text-xs text-slate-500 font-semibold uppercase">Category</div>
                  <div className="font-semibold text-navy">{form.category}</div>
                  <div className="text-xs text-slate-500 font-semibold uppercase pt-2">Title</div>
                  <div className="font-semibold text-navy">{form.title}</div>
                  <div className="text-xs text-slate-500 font-semibold uppercase pt-2">Priority</div>
                  <div className="font-medium text-navy capitalize">
                    {form.priority || 'Auto-detect (rule-based)'}
                  </div>
                </div>

                <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 space-y-1.5">
                  <div className="text-xs text-slate-500 font-semibold uppercase">Location</div>
                  <div className="font-semibold text-navy">
                    {[form.landmark.trim(), form.ward].filter(Boolean).join(', ')}
                  </div>
                  <div className="font-mono text-xs text-slate-600">
                    {form.latitude}, {form.longitude}
                  </div>
                  <div className="text-xs text-slate-500 font-semibold uppercase pt-2">
                    Photographs Attached
                  </div>
                  <div className="font-medium text-navy">
                    {imageFiles.length > 0
                      ? `${imageFiles.length} file(s): ${imageFiles.map((f) => f.name).join(', ')}`
                      : 'No photos attached (optional)'}
                  </div>
                </div>
              </div>

              <div className="rounded-xl bg-slate-50 border border-slate-200 p-4 text-sm">
                <div className="text-xs text-slate-500 font-semibold uppercase mb-1">Description</div>
                <p className="text-slate-700 leading-relaxed">{form.description}</p>
              </div>

              {submitting && uploadProgress > 0 && (
                <div className="space-y-1">
                  <div className="flex justify-between text-xs text-slate-600">
                    <span>Uploading evidence & running AI checks...</span>
                    <span>{uploadProgress}%</span>
                  </div>
                  <div className="w-full h-2.5 bg-slate-100 rounded-full overflow-hidden">
                    <div
                      className="h-full bg-civic-teal transition-all"
                      style={{ width: `${uploadProgress}%` }}
                    />
                  </div>
                </div>
              )}
            </div>
          )}

          <div className="flex items-center justify-between pt-4 border-t border-slate-100">
            <button
              type="button"
              onClick={() => (step === 1 ? window.history.back() : setStep((s) => s - 1))}
              className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-slate-600 hover:bg-slate-100"
            >
              <ArrowLeft className="w-4 h-4" />
              {step === 1 ? 'Cancel' : 'Back'}
            </button>

            {step < 4 ? (
              <button
                type="button"
                onClick={nextStep}
                className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
              >
                Continue
                <ArrowRight className="w-4 h-4" />
              </button>
            ) : (
              <button
                type="button"
                onClick={handleSubmit}
                disabled={submitting}
                className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-purple hover:opacity-95 disabled:opacity-60"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                {submitting ? 'Submitting & Verifying...' : 'Submit & Run AI Verification'}
              </button>
            )}
          </div>
        </div>
      </div>
    </DashboardLayout>
  );
}
