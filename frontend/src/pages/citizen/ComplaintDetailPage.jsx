import { useCallback, useEffect, useState } from 'react';
import { Link, useParams } from 'react-router-dom';
import {
  AlertTriangle,
  ArrowLeft,
  Ban,
  Building2,
  History,
  LayoutDashboard,
  MapPin,
  RefreshCw,
  RotateCcw,
  Star,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { AuthImage } from '../../components/common/AuthImage';
import { SlaBadge } from '../../components/common/SlaBadge';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { ErrorBanner, LoadingState } from '../../components/common/States';
import { AIVerificationPanel } from '../../components/complaints/AIVerificationPanel';
import { ComplaintTimeline } from '../../components/complaints/ComplaintTimeline';
import {
  ReopenComplaintModal,
  WithdrawComplaintModal,
} from '../../components/complaints/ActionModals';
import { CivicMap } from '../../components/maps/CivicMap';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { complaintService } from '../../services/complaintService';
import { aiService } from '../../services/aiService';
import { ROLE_HOME_ROUTE } from '../../utils/constants';
import { extractErrorMessage, formatDateTime } from '../../utils/formatters';

export function ComplaintDetailPage() {
  const { identifier } = useParams();
  const { user } = useAuth();
  const toast = useToast();

  const [complaint, setComplaint] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [reverifying, setReverifying] = useState(false);
  const [showWithdraw, setShowWithdraw] = useState(false);
  const [withdrawing, setWithdrawing] = useState(false);
  const [showReopen, setShowReopen] = useState(false);
  const [reopening, setReopening] = useState(false);

  const [rating, setRating] = useState(5);
  const [confirmed, setConfirmed] = useState(true);
  const [comment, setComment] = useState('');
  const [savingFeedback, setSavingFeedback] = useState(false);

  const loadDetail = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await complaintService.getByIdentifier(identifier);
      setComplaint(data);
      if (data.feedback) {
        setRating(data.feedback.rating);
        setConfirmed(data.feedback.is_resolved_confirmed);
        setComment(data.feedback.comment || '');
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [identifier]);

  useEffect(() => {
    loadDetail();
  }, [loadDetail]);

  const handleReverify = async () => {
    setReverifying(true);
    try {
      const res = await aiService.reverify(identifier);
      setComplaint(res.complaint);
      toast.success('AI re-verification complete and logged to history.');
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setReverifying(false);
    }
  };

  const handleWithdraw = async (reason) => {
    setWithdrawing(true);
    try {
      const res = await complaintService.withdraw(complaint.tracking_code, reason);
      setComplaint(res.complaint);
      setShowWithdraw(false);
      toast.success(`Complaint ${complaint.tracking_code} withdrawn.`);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setWithdrawing(false);
    }
  };

  const handleReopen = async (reason) => {
    setReopening(true);
    try {
      const res = await complaintService.reopen(complaint.tracking_code, reason);
      setComplaint(res.complaint);
      setShowReopen(false);
      toast.success(`Complaint ${complaint.tracking_code} reopened.`);
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setReopening(false);
    }
  };

  const handleFeedbackSubmit = async (e) => {
    e.preventDefault();
    setSavingFeedback(true);
    try {
      const res = await complaintService.submitFeedback(complaint.tracking_code, {
        rating,
        is_resolved_confirmed: confirmed,
        comment,
      });
      setComplaint(res.complaint);
      toast.success('Feedback saved. Thank you!');
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setSavingFeedback(false);
    }
  };

  const canStaffAction = user?.role === 'admin' || user?.role === 'officer';
  const isOwner = user?.role === 'citizen' && complaint?.citizen_id === user?.id;
  const canWithdraw =
    isOwner && complaint && !['resolved', 'rejected', 'withdrawn'].includes(complaint.status);
  const canReopen = isOwner && complaint && complaint.status === 'resolved';
  const backRoute = ROLE_HOME_ROUTE[user?.role] || '/dashboard';

  const sidebarNav =
    user?.role === 'admin'
      ? [
          { label: 'Admin Control Center', to: '/admin', icon: LayoutDashboard, end: true },
          { label: 'Authorized Map', to: '/map', icon: MapPin },
        ]
      : user?.role === 'officer'
        ? [
            { label: 'Assigned Work Queue', to: '/officer', icon: LayoutDashboard, end: true },
            { label: 'Authorized Map', to: '/map', icon: MapPin },
          ]
        : CITIZEN_NAV_ITEMS;

  const evidencePhotos = complaint?.images?.length
    ? complaint.images
    : complaint?.image_url
      ? [{ id: 'legacy-ev', url: complaint.image_url }]
      : [];

  const resolutionPhotos = complaint?.resolution_images?.length
    ? complaint.resolution_images
    : complaint?.resolution_image_url
      ? [{ id: 'legacy-res', url: complaint.resolution_image_url }]
      : [];

  return (
    <DashboardLayout
      title={complaint ? `Complaint #${complaint.tracking_code}` : 'Complaint Details'}
      subtitle="Full status timeline, AI verification history, and resolution details"
      navItems={sidebarNav}
      headerAction={
        <div className="flex items-center gap-2">
          {canWithdraw && (
            <button
              type="button"
              onClick={() => setShowWithdraw(true)}
              className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-sm font-semibold text-red-700 bg-red-50 border border-red-200 hover:bg-red-100"
            >
              <Ban className="w-4 h-4" />
              Withdraw
            </button>
          )}
          {canStaffAction && complaint && (
            <button
              type="button"
              disabled={reverifying}
              onClick={handleReverify}
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold text-white bg-civic-purple hover:opacity-95 disabled:opacity-60"
            >
              <RefreshCw className={`w-4 h-4 ${reverifying ? 'animate-spin' : ''}`} />
              {reverifying ? 'Running...' : 'Re-run AI'}
            </button>
          )}
        </div>
      }
    >
      <div className="space-y-6">
        <Link
          to={backRoute}
          className="inline-flex items-center gap-1.5 text-sm font-semibold text-slate-600 hover:text-navy"
        >
          <ArrowLeft className="w-4 h-4" />
          Back to Dashboard
        </Link>

        {error && <ErrorBanner message={error} onRetry={loadDetail} />}
        {loading ? (
          <LoadingState message="Loading complaint details..." />
        ) : complaint ? (
          <>
            <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-5">
              <div className="flex flex-wrap items-start justify-between gap-4 border-b border-slate-100 pb-4">
                <div>
                  <div className="flex flex-wrap items-center gap-2">
                    <span className="font-mono font-bold text-sm text-civic-teal">
                      #{complaint.tracking_code}
                    </span>
                    <PriorityBadge priority={complaint.priority} />
                    <span className="text-xs font-medium text-slate-500">{complaint.category}</span>
                  </div>
                  <h2 className="font-heading text-2xl font-bold text-navy mt-1">
                    {complaint.title}
                  </h2>
                  <p className="text-sm text-slate-600 mt-1 leading-relaxed">
                    {complaint.description}
                  </p>
                </div>
                <div className="flex flex-wrap items-center gap-2">
                  <SlaBadge complaint={complaint} />
                  <StatusBadge status={complaint.status} />
                </div>
              </div>

              {complaint.is_escalated && (
                <div className="rounded-xl bg-red-50 border border-red-200 p-4 text-sm text-red-900 flex items-start gap-3">
                  <AlertTriangle className="w-5 h-5 text-red-600 shrink-0 mt-0.5" />
                  <div>
                    <div className="font-semibold">
                      SLA Escalated (Level {complaint.escalation_level || 1})
                    </div>
                    <p className="text-xs mt-0.5">
                      {complaint.escalation_reason || 'Resolution deadline exceeded; escalated to higher municipal authority.'}
                    </p>
                  </div>
                </div>
              )}

              {complaint.requires_citizen_confirmation && isOwner && (
                <div className="rounded-xl bg-amber-50 border border-amber-200 p-4 text-sm text-amber-950 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <div className="font-semibold">Resolution Awaiting Your Confirmation</div>
                    <p className="text-xs mt-0.5">
                      Please inspect the before-and-after evidence below. Confirm via feedback if solved, or reopen if the issue persists.
                    </p>
                  </div>
                  {canReopen && (
                    <button
                      type="button"
                      onClick={() => setShowReopen(true)}
                      className="inline-flex items-center gap-1.5 px-3.5 py-2 rounded-xl text-xs font-semibold bg-amber-600 text-white hover:bg-amber-700"
                    >
                      <RotateCcw className="w-3.5 h-3.5" />
                      Reopen Issue
                    </button>
                  )}
                </div>
              )}

              {complaint.status === 'withdrawn' && complaint.withdrawal_reason && (
                <div className="rounded-xl bg-slate-100 border border-slate-300 p-4 text-sm text-slate-700">
                  <div className="font-semibold text-navy mb-0.5">Complaint Withdrawn</div>
                  <p>Reason: {complaint.withdrawal_reason}</p>
                  {complaint.withdrawn_at && (
                    <p className="text-xs text-slate-500 mt-1">
                      Withdrawn on {formatDateTime(complaint.withdrawn_at)}
                    </p>
                  )}
                </div>
              )}

              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-7 space-y-4">
                  <h3 className="font-heading font-semibold text-navy text-base">
                    Complaint Status Timeline
                  </h3>
                  <ComplaintTimeline history={complaint.status_history} />
                </div>

                <div className="lg:col-span-5 space-y-4">
                  <div className="rounded-xl bg-civic-bg border border-civic-border p-4 space-y-2 text-sm">
                    <div className="flex items-center gap-2 font-heading font-semibold text-navy">
                      <Building2 className="w-4 h-4 text-civic-teal" />
                      Department & Metadata
                    </div>
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500">Department</span>
                      <span className="font-semibold text-navy text-right">
                        {complaint.department_name || 'Pending assignment'}
                      </span>
                    </div>
                    {complaint.assigned_officer_name && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Assigned Officer</span>
                        <span className="font-semibold text-navy text-right">
                          {complaint.assigned_officer_name}
                        </span>
                      </div>
                    )}
                    <div className="flex justify-between gap-2">
                      <span className="text-slate-500">Submitted</span>
                      <span className="text-slate-700">{formatDateTime(complaint.created_at)}</span>
                    </div>
                    {complaint.sla_deadline_at && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Expected Resolution</span>
                        <span className={complaint.is_sla_breached ? 'text-red-700 font-semibold' : complaint.is_approaching_breach ? 'text-orange-700 font-semibold' : 'text-slate-700'}>
                          {formatDateTime(complaint.sla_deadline_at)}
                        </span>
                      </div>
                    )}
                    {complaint.acknowledged_at && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Acknowledged</span>
                        <span className="text-emerald-700 font-medium">{formatDateTime(complaint.acknowledged_at)}</span>
                      </div>
                    )}
                    {complaint.work_started_at && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Work Started</span>
                        <span className="text-slate-700">{formatDateTime(complaint.work_started_at)}</span>
                      </div>
                    )}
                    {complaint.delay_reason && (
                      <div className="text-xs text-amber-900 bg-amber-50 border border-amber-200 rounded-lg px-2.5 py-1.5 mt-1">
                        <strong>Delay Reason:</strong> {complaint.delay_reason}
                      </div>
                    )}
                    {complaint.support_count > 0 && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Resident Supports</span>
                        <span className="font-semibold text-civic-teal">{complaint.support_count}</span>
                      </div>
                    )}
                    {complaint.priority_override_reason && (
                      <div className="text-xs text-purple-800 bg-purple-50 border border-purple-200 rounded-lg px-2.5 py-1.5 mt-1">
                        <strong>Priority Override:</strong> {complaint.priority_override_reason}
                      </div>
                    )}
                    {complaint.resolved_at && (
                      <div className="flex justify-between gap-2">
                        <span className="text-slate-500">Resolved</span>
                        <span className="text-emerald-700 font-semibold">
                          {formatDateTime(complaint.resolved_at)}
                        </span>
                      </div>
                    )}
                    <div className="flex items-start gap-1.5 text-xs text-slate-600 pt-1">
                      <MapPin className="w-3.5 h-3.5 text-civic-teal shrink-0 mt-0.5" />
                      <span>
                        {complaint.address_label || complaint.ward || 'Kuppam'}
                      </span>
                    </div>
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
                </div>
              </div>
            </div>

            {/* Before & After Photograph Comparison */}
            {(evidencePhotos.length > 0 || resolutionPhotos.length > 0) && (
              <div className="bg-white rounded-card border border-civic-border shadow-card p-6 grid grid-cols-1 md:grid-cols-2 gap-6">
                <div className="space-y-3">
                  <h3 className="font-heading font-semibold text-sm text-navy uppercase">
                    Before — Evidence Photos ({evidencePhotos.length})
                  </h3>
                  {evidencePhotos.length === 0 ? (
                    <p className="text-xs text-slate-400">No evidence photos attached.</p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {evidencePhotos.map((img) => (
                        <AuthImage
                          key={img.id}
                          src={img.url}
                          alt="Complaint evidence"
                          className="w-full h-44 object-contain rounded-xl bg-slate-100 border border-slate-200"
                        />
                      ))}
                    </div>
                  )}
                </div>

                <div className="space-y-3">
                  <h3 className="font-heading font-semibold text-sm text-emerald-700 uppercase">
                    After — Resolution Proof ({resolutionPhotos.length})
                  </h3>
                  {resolutionPhotos.length === 0 ? (
                    <p className="text-xs text-slate-400">
                      No resolution proof uploaded yet.
                    </p>
                  ) : (
                    <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                      {resolutionPhotos.map((img) => (
                        <AuthImage
                          key={img.id}
                          src={img.url}
                          alt="Resolution proof"
                          className="w-full h-44 object-contain rounded-xl bg-emerald-50 border border-emerald-200"
                        />
                      ))}
                    </div>
                  )}
                </div>
              </div>
            )}

            {/* Resolution Verification & Citizen Feedback */}
            {complaint.status === 'resolved' && isOwner && (
              <form
                onSubmit={handleFeedbackSubmit}
                className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4"
              >
                <div className="flex items-center gap-2 font-heading font-bold text-navy text-base">
                  <Star className="w-5 h-5 text-amber-500 fill-amber-400" />
                  Verify Resolution & Submit Feedback
                </div>

                <div className="flex flex-wrap gap-3 text-sm">
                  <label className="inline-flex items-center gap-2 px-3 py-2 rounded-xl border border-slate-200 cursor-pointer">
                    <input
                      type="radio"
                      checked={confirmed}
                      onChange={() => setConfirmed(true)}
                      className="accent-civic-teal"
                    />
                    Yes, issue is resolved
                  </label>
                  <label className="inline-flex items-center gap-2 px-3 py-2 rounded-xl border border-slate-200 cursor-pointer">
                    <input
                      type="radio"
                      checked={!confirmed}
                      onChange={() => setConfirmed(false)}
                      className="accent-red-600"
                    />
                    No, resolution is unsatisfactory
                  </label>
                </div>

                <div className="flex items-center gap-1">
                  {[1, 2, 3, 4, 5].map((star) => (
                    <button
                      key={star}
                      type="button"
                      onClick={() => setRating(star)}
                      className="p-1"
                      aria-label={`Rate ${star} stars`}
                    >
                      <Star
                        className={`w-6 h-6 ${
                          star <= rating
                            ? 'text-amber-500 fill-amber-400'
                            : 'text-slate-300'
                        }`}
                      />
                    </button>
                  ))}
                  <span className="text-xs font-semibold text-slate-600 ml-2">{rating}/5</span>
                </div>

                <textarea
                  rows={2}
                  value={comment}
                  onChange={(e) => setComment(e.target.value)}
                  placeholder="Share feedback on the quality and timeliness of resolution..."
                  className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                />

                <div className="flex justify-end">
                  <button
                    type="submit"
                    disabled={savingFeedback}
                    className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
                  >
                    {savingFeedback
                      ? 'Saving...'
                      : complaint.feedback
                        ? 'Update Feedback'
                        : 'Submit Feedback'}
                  </button>
                </div>
              </form>
            )}

            <AIVerificationPanel
              verification={complaint.ai_verification}
              imageUrl={complaint.image_url}
              title={complaint.title}
            />

            {complaint.verification_history?.length > 1 && (
              <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                <div className="flex items-center gap-2 font-heading font-semibold text-navy">
                  <History className="w-5 h-5 text-civic-purple" />
                  AI Verification History ({complaint.verification_history.length} runs)
                </div>
                <div className="overflow-x-auto">
                  <table className="w-full text-sm text-left">
                    <thead className="bg-slate-50 text-xs uppercase text-slate-500 border-b border-slate-200">
                      <tr>
                        <th className="px-3 py-2">Timestamp</th>
                        <th className="px-3 py-2">Engine</th>
                        <th className="px-3 py-2">Verdict</th>
                        <th className="px-3 py-2">Confidence</th>
                        <th className="px-3 py-2">Duplicate</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {complaint.verification_history.map((v) => (
                        <tr key={v.id}>
                          <td className="px-3 py-2 text-xs text-slate-600">
                            {formatDateTime(v.verified_at)}
                          </td>
                          <td className="px-3 py-2 font-mono text-xs">{v.engine_mode}</td>
                          <td className="px-3 py-2 font-semibold">
                            {v.is_verified ? (
                              <span className="text-emerald-700">Verified</span>
                            ) : (
                              <span className="text-amber-700">Needs Review</span>
                            )}
                          </td>
                          <td className="px-3 py-2 font-semibold">{v.confidence_percent}%</td>
                          <td className="px-3 py-2">{v.is_duplicate ? 'Yes' : 'No'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}

            {/* Location Map: Authorized staff OR owning citizen viewing ONLY their own single complaint pin */}
            {(canStaffAction || isOwner) && (
              <div className="space-y-2">
                <h3 className="font-heading font-semibold text-sm text-navy">
                  {isOwner ? 'Your Complaint Location (Private Single Pin)' : 'Complaint Location'}
                </h3>
                <CivicMap
                  geojson={{
                    type: 'FeatureCollection',
                    features: [
                      {
                        type: 'Feature',
                        geometry: {
                          type: 'Point',
                          coordinates: [complaint.longitude, complaint.latitude],
                        },
                        properties: {
                          id: complaint.id,
                          tracking_code: complaint.tracking_code,
                          title: complaint.title,
                          category: complaint.category,
                          status: complaint.status,
                          priority: complaint.priority,
                          address_label: complaint.address_label,
                          department_name: complaint.department_name,
                          assigned_officer_name: complaint.assigned_officer_name,
                          created_at: complaint.created_at,
                        },
                      },
                    ],
                  }}
                  height="280px"
                />
              </div>
            )}
          </>
        ) : null}
      </div>

      <WithdrawComplaintModal
        complaint={showWithdraw ? complaint : null}
        submitting={withdrawing}
        onClose={() => setShowWithdraw(false)}
        onConfirm={handleWithdraw}
      />

      <ReopenComplaintModal
        complaint={showReopen ? complaint : null}
        submitting={reopening}
        onClose={() => setShowReopen(false)}
        onConfirm={handleReopen}
      />
    </DashboardLayout>
  );
}
