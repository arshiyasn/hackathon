import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { FilePlus2, FileText, Search } from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../../components/common/States';
import { WithdrawComplaintModal } from '../../components/complaints/ActionModals';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { useToast } from '../../context/ToastContext';
import { complaintService } from '../../services/complaintService';
import { CIVIC_CATEGORIES, COMPLAINT_STATUSES } from '../../utils/constants';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function MyComplaintsPage() {
  const toast = useToast();
  const [complaints, setComplaints] = useState([]);
  const [pagination, setPagination] = useState({ page: 1, pages: 1, total: 0 });
  const [filters, setFilters] = useState({ search: '', status: '', category: '', page: 1 });
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [withdrawTarget, setWithdrawTarget] = useState(null);
  const [withdrawing, setWithdrawing] = useState(false);

  const loadComplaints = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const res = await complaintService.list({ ...filters, per_page: 10 });
      setComplaints(res.complaints || []);
      setPagination(res.pagination || { page: 1, pages: 1, total: 0 });
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [filters]);

  useEffect(() => {
    loadComplaints();
  }, [loadComplaints]);

  const handleWithdraw = async (reason) => {
    if (!withdrawTarget) return;
    setWithdrawing(true);
    try {
      await complaintService.withdraw(withdrawTarget.tracking_code, reason);
      toast.success(`Complaint ${withdrawTarget.tracking_code} withdrawn.`);
      setWithdrawTarget(null);
      await loadComplaints();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setWithdrawing(false);
    }
  };

  return (
    <DashboardLayout
      title="My Complaints"
      subtitle={`${pagination.total} submitted grievance(s)`}
      navItems={CITIZEN_NAV_ITEMS}
      headerAction={
        <Link
          to="/report"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
        >
          <FilePlus2 className="w-4 h-4" />
          New
        </Link>
      }
    >
      <div className="space-y-5">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap gap-3">
          <div className="relative flex-1 min-w-[200px]">
            <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
            <input
              type="text"
              value={filters.search}
              onChange={(e) => setFilters({ ...filters, search: e.target.value, page: 1 })}
              placeholder="Search tracking code or title..."
              className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
            />
          </div>
          <select
            value={filters.status}
            onChange={(e) => setFilters({ ...filters, status: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
          >
            <option value="">All Statuses</option>
            {COMPLAINT_STATUSES.map((s) => (
              <option key={s.value} value={s.value}>{s.label}</option>
            ))}
          </select>
          <select
            value={filters.category}
            onChange={(e) => setFilters({ ...filters, category: e.target.value, page: 1 })}
            className="rounded-xl border border-slate-300 px-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
          >
            <option value="">All Categories</option>
            {CIVIC_CATEGORIES.map((c) => (
              <option key={c} value={c}>{c}</option>
            ))}
          </select>
        </div>

        {error && <ErrorBanner message={error} onRetry={loadComplaints} />}

        {loading ? (
          <LoadingState message="Loading complaint history..." />
        ) : complaints.length === 0 ? (
          <EmptyState
            icon={FileText}
            title="No matching complaints"
            description="Try clearing filters or submit a new Kuppam grievance."
          />
        ) : (
          <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
            <table className="w-full text-sm text-left">
              <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
                <tr>
                  <th className="px-4 py-3">Tracking ID</th>
                  <th className="px-4 py-3">Title & Category</th>
                  <th className="px-4 py-3">Priority</th>
                  <th className="px-4 py-3">Status</th>
                  <th className="px-4 py-3">Date</th>
                  <th className="px-4 py-3 text-right">Action</th>
                </tr>
              </thead>
              <tbody className="divide-y divide-slate-100">
                {complaints.map((c) => {
                  const canWithdraw = !['resolved', 'rejected', 'withdrawn'].includes(c.status);
                  return (
                    <tr key={c.id} className="hover:bg-slate-50/80">
                      <td className="px-4 py-3 font-mono font-bold text-civic-teal whitespace-nowrap">
                        <Link to={`/complaints/${c.tracking_code}`} className="hover:underline">
                          #{c.tracking_code}
                        </Link>
                      </td>
                      <td className="px-4 py-3">
                        <Link
                          to={`/complaints/${c.tracking_code}`}
                          className="font-semibold text-navy hover:text-civic-teal"
                        >
                          {c.title}
                        </Link>
                        <div className="text-xs text-slate-500">{c.category}</div>
                      </td>
                      <td className="px-4 py-3"><PriorityBadge priority={c.priority} /></td>
                      <td className="px-4 py-3"><StatusBadge status={c.status} /></td>
                      <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                        {formatDate(c.created_at)}
                      </td>
                      <td className="px-4 py-3 text-right whitespace-nowrap">
                        <div className="inline-flex items-center gap-2">
                          <Link
                            to={`/complaints/${c.tracking_code}`}
                            className="text-xs font-semibold text-civic-teal hover:underline"
                          >
                            View
                          </Link>
                          {canWithdraw && (
                            <button
                              type="button"
                              onClick={() => setWithdrawTarget(c)}
                              className="px-2.5 py-1 rounded-lg text-xs font-semibold text-red-700 bg-red-50 border border-red-200 hover:bg-red-100"
                            >
                              Withdraw
                            </button>
                          )}
                        </div>
                      </td>
                    </tr>
                  );
                })}
              </tbody>
            </table>
          </div>
        )}

        {pagination.pages > 1 && (
          <div className="flex items-center justify-end gap-2">
            <button
              type="button"
              disabled={pagination.page <= 1}
              onClick={() => setFilters((f) => ({ ...f, page: f.page - 1 }))}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-300 bg-white disabled:opacity-40"
            >
              Previous
            </button>
            <span className="text-xs text-slate-600">
              Page {pagination.page} of {pagination.pages}
            </span>
            <button
              type="button"
              disabled={pagination.page >= pagination.pages}
              onClick={() => setFilters((f) => ({ ...f, page: f.page + 1 }))}
              className="px-3 py-1.5 rounded-lg text-xs font-semibold border border-slate-300 bg-white disabled:opacity-40"
            >
              Next
            </button>
          </div>
        )}
      </div>

      <WithdrawComplaintModal
        complaint={withdrawTarget}
        submitting={withdrawing}
        onClose={() => setWithdrawTarget(null)}
        onConfirm={handleWithdraw}
      />
    </DashboardLayout>
  );
}
