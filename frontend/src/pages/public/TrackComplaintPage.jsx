import { useCallback, useEffect, useState } from 'react';
import { Link, useSearchParams } from 'react-router-dom';
import { Building2, Lock, MapPin, Search, ShieldCheck, Star } from 'lucide-react';
import { Footer } from '../../components/layout/Footer';
import { PublicNavbar } from '../../components/layout/PublicNavbar';
import { AuthImage } from '../../components/common/AuthImage';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { ErrorBanner, LoadingState } from '../../components/common/States';
import { ComplaintTimeline } from '../../components/complaints/ComplaintTimeline';
import { AIVerificationPanel } from '../../components/complaints/AIVerificationPanel';
import { useAuth } from '../../context/AuthContext';
import { complaintService } from '../../services/complaintService';
import { extractErrorMessage, formatDateTime } from '../../utils/formatters';

export function TrackComplaintPage() {
  const [searchParams, setSearchParams] = useSearchParams();
  const initialCode = searchParams.get('code') || '';
  const { isAuthenticated } = useAuth();

  const [query, setQuery] = useState(initialCode);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState('');
  const [complaint, setComplaint] = useState(null);
  const [showAI, setShowAI] = useState(false);

  const performSearch = useCallback(
    async (codeToSearch) => {
      const cleaned = codeToSearch.trim().toUpperCase();
      if (!cleaned) return;
      if (!isAuthenticated) {
        setError('Please sign in to track complaint details and protect citizen privacy.');
        return;
      }
      setLoading(true);
      setError('');
      setComplaint(null);
      setShowAI(false);

      try {
        const data = await complaintService.getByIdentifier(cleaned);
        setComplaint(data);
      } catch (err) {
        if (err.response?.status === 404) {
          setError(`No complaint found for "${cleaned}".`);
        } else if (err.response?.status === 403) {
          setError('You are not authorized to view this complaint.');
        } else {
          setError(extractErrorMessage(err));
        }
      } finally {
        setLoading(false);
      }
    },
    [isAuthenticated]
  );

  useEffect(() => {
    if (initialCode && isAuthenticated) performSearch(initialCode);
  }, [initialCode, isAuthenticated, performSearch]);

  const handleSubmit = (e) => {
    e.preventDefault();
    const cleaned = query.trim().toUpperCase();
    if (!cleaned) return;
    setSearchParams({ code: cleaned });
    performSearch(cleaned);
  };

  return (
    <div className="min-h-screen flex flex-col bg-civic-bg">
      <PublicNavbar />

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 sm:px-6 lg:px-8 py-10 space-y-6">
        <div className="text-center max-w-2xl mx-auto">
          <h1 className="font-heading text-3xl font-bold text-navy">Track Your Complaint</h1>
          <p className="text-sm text-slate-600 mt-1">
            Sign in and enter your tracking ID (for example{' '}
            <span className="font-mono font-semibold text-navy">CF-2026-009</span>) to view your
            complete status timeline, inspection notes, and before/after proof photos.
          </p>
        </div>

        <form
          onSubmit={handleSubmit}
          className="bg-white rounded-2xl border border-civic-border shadow-card p-3 flex flex-col sm:flex-row gap-2 max-w-2xl mx-auto"
        >
          <div className="relative flex-1">
            <Search className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder="Enter tracking code (e.g. CF-2026-009)"
              className="w-full rounded-xl pl-10 pr-4 py-2.5 text-sm border border-transparent focus:outline-none focus:ring-2 focus:ring-civic-teal uppercase font-mono"
            />
          </div>
          <button
            type="submit"
            disabled={loading}
            className="px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark transition-colors disabled:opacity-60"
          >
            {loading ? 'Searching...' : 'Track'}
          </button>
        </form>

        {!isAuthenticated && (
          <div className="max-w-2xl mx-auto bg-blue-50 border border-blue-200 rounded-xl px-4 py-4 text-sm text-blue-950 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
            <div className="flex items-start gap-2.5">
              <Lock className="w-5 h-5 shrink-0 mt-0.5 text-blue-700" />
              <span>
                For privacy protection, complaint locations, photographs, and timelines are only
                visible to the owning citizen and authorized municipal staff.
              </span>
            </div>
            <Link
              to="/login"
              className="px-4 py-2 rounded-xl bg-navy text-white text-xs font-semibold hover:bg-navy-light shrink-0 text-center"
            >
              Sign In
            </Link>
          </div>
        )}

        {error && <ErrorBanner message={error} />}
        {loading && <LoadingState message="Fetching complaint status..." />}

        {complaint && (
          <div className="space-y-6">
            <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-sm text-civic-teal">
                      #{complaint.tracking_code}
                    </span>
                    <PriorityBadge priority={complaint.priority} />
                  </div>
                  <h2 className="font-heading text-2xl font-bold text-navy mt-1">
                    {complaint.title}
                  </h2>
                  <p className="text-sm text-slate-600 mt-1">{complaint.description}</p>
                </div>
                <StatusBadge status={complaint.status} />
              </div>

              {complaint.status === 'withdrawn' && complaint.withdrawal_reason && (
                <div className="rounded-xl bg-slate-100 border border-slate-300 p-4 text-sm text-slate-700">
                  <div className="font-semibold text-navy mb-0.5">Complaint Withdrawn</div>
                  <p>Reason: {complaint.withdrawal_reason}</p>
                  {complaint.withdrawn_at && (
                    <div className="text-xs text-slate-500 mt-1">
                      Withdrawn on {formatDateTime(complaint.withdrawn_at)}
                    </div>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-7 space-y-4">
                  <h3 className="font-heading font-semibold text-navy text-base">Status Timeline</h3>
                  <ComplaintTimeline history={complaint.status_history} />
                </div>

                <div className="lg:col-span-5 space-y-4">
                  <div className="rounded-xl bg-civic-bg border border-civic-border p-4 space-y-2 text-sm">
                    <div className="flex items-center gap-2 font-heading font-semibold text-navy">
                      <Building2 className="w-4 h-4 text-civic-teal" />
                      Assigned Department
                    </div>
                    <div className="font-semibold text-navy">
                      {complaint.department_name || 'Pending department assignment'}
                    </div>
                    {complaint.assigned_officer_name && (
                      <div className="text-xs text-slate-600">
                        Assigned Officer:{' '}
                        <span className="font-semibold text-navy">
                          {complaint.assigned_officer_name}
                        </span>
                      </div>
                    )}
                    <div className="text-xs text-slate-500">Category: {complaint.category}</div>
                    <div className="text-xs text-slate-500 flex items-center gap-1">
                      <MapPin className="w-3.5 h-3.5" />
                      {complaint.address_label || complaint.ward || 'Kuppam'}
                    </div>
                    <div className="text-xs text-slate-500">
                      Submitted: {formatDateTime(complaint.created_at)}
                    </div>
                    {complaint.resolved_at && (
                      <div className="text-xs text-emerald-700 font-semibold">
                        Resolved: {formatDateTime(complaint.resolved_at)}
                      </div>
                    )}
                  </div>

                  {complaint.inspection_notes && (
                    <div className="rounded-xl bg-blue-50 border border-blue-200 p-4 text-sm text-blue-950">
                      <div className="font-semibold mb-1">Inspection Notes</div>
                      <p>{complaint.inspection_notes}</p>
                    </div>
                  )}

                  {complaint.resolution_notes && (
                    <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-4 text-sm text-emerald-900">
                      <div className="font-semibold mb-1">Resolution Details</div>
                      <p>{complaint.resolution_notes}</p>
                    </div>
                  )}

                  {complaint.feedback && (
                    <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-sm text-amber-950">
                      <div className="flex items-center gap-1 font-semibold mb-1">
                        <Star className="w-4 h-4 fill-amber-400 text-amber-500" />
                        Citizen Feedback ({complaint.feedback.rating}/5)
                      </div>
                      <p className="text-xs">
                        {complaint.feedback.is_resolved_confirmed
                          ? 'Resolution confirmed by citizen.'
                          : 'Flagged as unsatisfactory by citizen.'}
                      </p>
                      {complaint.feedback.comment && (
                        <p className="text-xs mt-1">{complaint.feedback.comment}</p>
                      )}
                    </div>
                  )}

                  {(complaint.image_url || complaint.resolution_image_url) && (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {complaint.image_url && (
                        <div className="space-y-1">
                          <div className="text-[11px] font-semibold uppercase text-slate-500">
                            Before (Evidence)
                          </div>
                          <AuthImage
                            src={complaint.image_url}
                            alt={complaint.title}
                            className="w-full h-40 object-contain rounded-xl bg-slate-100 border border-slate-200"
                          />
                        </div>
                      )}
                      {complaint.resolution_image_url && (
                        <div className="space-y-1">
                          <div className="text-[11px] font-semibold uppercase text-emerald-700">
                            After (Resolved)
                          </div>
                          <AuthImage
                            src={complaint.resolution_image_url}
                            alt="Resolution proof"
                            className="w-full h-40 object-contain rounded-xl bg-emerald-50 border border-emerald-200"
                          />
                        </div>
                      )}
                    </div>
                  )}

                  <div className="flex flex-col gap-2">
                    <Link
                      to={`/complaints/${complaint.tracking_code}`}
                      className="w-full text-center py-2.5 px-4 rounded-xl text-sm font-semibold bg-navy text-white hover:bg-navy-light"
                    >
                      Open Full Complaint Workspace
                    </Link>
                    {complaint.ai_verification && (
                      <button
                        type="button"
                        onClick={() => setShowAI((prev) => !prev)}
                        className="w-full inline-flex items-center justify-center gap-2 py-2.5 px-4 rounded-xl text-sm font-semibold bg-civic-purple text-white hover:opacity-95"
                      >
                        <ShieldCheck className="w-4 h-4" />
                        {showAI ? 'Hide AI Verification Report' : 'View AI Verification Report'}
                      </button>
                    )}
                  </div>
                </div>
              </div>
            </div>

            {showAI && complaint.ai_verification && (
              <AIVerificationPanel
                verification={complaint.ai_verification}
                imageUrl={complaint.image_url}
                title={complaint.title}
              />
            )}
          </div>
        )}
      </main>

      <Footer />
    </div>
  );
}
