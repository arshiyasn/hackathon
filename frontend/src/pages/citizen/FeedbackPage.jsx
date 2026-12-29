import { useCallback, useEffect, useState } from 'react';
import { CheckCircle2, Loader2, MessageSquare, Star } from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { ErrorBanner, LoadingState } from '../../components/common/States';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { regionService } from '../../services/regionService';
import { complaintService } from '../../services/complaintService';
import { useToast } from '../../context/ToastContext';
import { FEEDBACK_CATEGORIES } from '../../utils/constants';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function FeedbackPage() {
  const toast = useToast();
  const [feedbackList, setFeedbackList] = useState([]);
  const [complaints, setComplaints] = useState([]);
  const [loading, setLoading] = useState(true);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState('');
  const [form, setForm] = useState({
    category: 'complaint_resolution',
    rating: 5,
    complaint_id: '',
    comment: '',
  });

  const loadData = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [fb, compRes] = await Promise.all([
        regionService.getMyFeedback(),
        complaintService.list({ per_page: 50 }).catch(() => ({ complaints: [] })),
      ]);
      setFeedbackList(fb || []);
      setComplaints(compRes.complaints || []);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadData();
  }, [loadData]);

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    setSubmitting(true);
    try {
      await regionService.submitFeedback({
        category: form.category,
        rating: Number(form.rating),
        complaint_id: form.complaint_id || null,
        comment: form.comment.trim() || null,
      });
      toast.success('Thank you! Your feedback has been submitted.');
      setForm({ category: 'complaint_resolution', rating: 5, complaint_id: '', comment: '' });
      await loadData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <DashboardLayout
      title="Service Feedback"
      subtitle="Share feedback on your civic experience and view responses from your municipality"
      navItems={CITIZEN_NAV_ITEMS}
    >
      <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
        <form
          onSubmit={handleSubmit}
          className="lg:col-span-5 bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4 h-fit"
        >
          <h2 className="font-heading font-bold text-navy text-base flex items-center gap-2">
            <MessageSquare className="w-4 h-4 text-civic-teal" />
            Submit Feedback
          </h2>

          {error && <ErrorBanner message={error} />}

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Feedback Category</label>
            <select
              value={form.category}
              onChange={(e) => setForm({ ...form, category: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              {FEEDBACK_CATEGORIES.map((c) => (
                <option key={c.value} value={c.value}>{c.label}</option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Related Complaint (Optional)</label>
            <select
              value={form.complaint_id}
              onChange={(e) => setForm({ ...form, complaint_id: e.target.value })}
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
            >
              <option value="">General platform feedback</option>
              {complaints.map((c) => (
                <option key={c.id} value={c.tracking_code}>
                  {c.tracking_code} — {c.title.slice(0, 40)}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Rating</label>
            <div className="flex items-center gap-2">
              {[1, 2, 3, 4, 5].map((star) => (
                <button
                  key={star}
                  type="button"
                  onClick={() => setForm({ ...form, rating: star })}
                  className="p-1.5 rounded-lg hover:bg-amber-50 transition-colors"
                  aria-label={`Rate ${star} stars`}
                >
                  <Star
                    className={`w-6 h-6 ${
                      star <= form.rating ? 'text-amber-400 fill-amber-400' : 'text-slate-300'
                    }`}
                  />
                </button>
              ))}
              <span className="text-xs font-semibold text-slate-600 ml-1">{form.rating} / 5</span>
            </div>
          </div>

          <div>
            <label className="block text-xs font-semibold text-navy mb-1">Comments</label>
            <textarea
              rows={4}
              value={form.comment}
              onChange={(e) => setForm({ ...form, comment: e.target.value })}
              placeholder="Tell us what went well or how your municipality can improve..."
              className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
            />
          </div>

          <button
            type="submit"
            disabled={submitting}
            className="w-full py-2.5 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark flex items-center justify-center gap-2 disabled:opacity-60"
          >
            {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
            Submit Feedback
          </button>
        </form>

        <div className="lg:col-span-7 bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
          <h2 className="font-heading font-bold text-navy text-base">My Submitted Feedback</h2>
          {loading ? (
            <LoadingState message="Loading feedback history..." />
          ) : feedbackList.length === 0 ? (
            <div className="text-sm text-slate-500 py-8 text-center">
              You have not submitted any feedback yet.
            </div>
          ) : (
            <div className="space-y-3">
              {feedbackList.map((item) => (
                <div key={item.id} className="rounded-xl border border-slate-200 p-4 space-y-2">
                  <div className="flex flex-wrap items-center justify-between gap-2">
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-bold uppercase tracking-wide text-civic-teal">
                        {item.category?.replace(/_/g, ' ')}
                      </span>
                      {item.tracking_code && (
                        <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-100 text-navy">
                          {item.tracking_code}
                        </span>
                      )}
                    </div>
                    <div className="flex items-center gap-2">
                      <span className="text-xs font-semibold text-amber-600">{item.rating}/5 ★</span>
                      <span className="text-[11px] uppercase px-2 py-0.5 rounded-full bg-slate-100 text-slate-600 font-semibold">
                        {item.status}
                      </span>
                    </div>
                  </div>
                  {item.comment && <p className="text-sm text-slate-700">{item.comment}</p>}
                  <div className="text-[11px] text-slate-400">{formatDate(item.created_at)}</div>
                  {item.admin_response && (
                    <div className="rounded-lg bg-teal-50 border border-teal-200 p-3 text-xs text-teal-900 space-y-1">
                      <div className="font-semibold flex items-center gap-1">
                        <CheckCircle2 className="w-3.5 h-3.5 text-civic-teal" />
                        Municipal Response ({item.responded_by_name || 'Administrator'}):
                      </div>
                      <p>{item.admin_response}</p>
                    </div>
                  )}
                </div>
              ))}
            </div>
          )}
        </div>
      </div>
    </DashboardLayout>
  );
}
