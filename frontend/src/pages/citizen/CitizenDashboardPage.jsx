import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import {
  ArrowRight,
  Ban,
  CheckCircle2,
  Clock,
  FilePlus2,
  FileText,
  LayoutDashboard,
  ListChecks,
  MessageSquare,
  Search,
  Sparkles,
  User as UserIcon,
  XCircle,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { AuthImage } from '../../components/common/AuthImage';
import { SlaBadge } from '../../components/common/SlaBadge';
import { StatCard } from '../../components/common/StatCard';
import { PriorityBadge, StatusBadge } from '../../components/common/Badges';
import { EmptyState, ErrorBanner, LoadingState } from '../../components/common/States';
import { WithdrawComplaintModal } from '../../components/complaints/ActionModals';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { analyticsService } from '../../services/analyticsService';
import { complaintService } from '../../services/complaintService';
import { extractErrorMessage, formatRelativeTime } from '../../utils/formatters';

// Citizens NEVER have access to the complete complaint map
export const CITIZEN_NAV_ITEMS = [
  { label: 'Dashboard', to: '/dashboard', icon: LayoutDashboard, end: true },
  { label: 'Report Complaint', to: '/report', icon: FilePlus2 },
  { label: 'My Complaints', to: '/my-complaints', icon: ListChecks },
  { label: 'Track Complaint', to: '/track', icon: Search },
  { label: 'Feedback', to: '/feedback', icon: MessageSquare },
  { label: 'Profile', to: '/profile', icon: UserIcon },
];

export function CitizenDashboardPage() {
  const { user } = useAuth();
  const toast = useToast();
  const [dashboard, setDashboard] = useState(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [withdrawTarget, setWithdrawTarget] = useState(null);
  const [withdrawing, setWithdrawing] = useState(false);

  const loadDashboard = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const data = await analyticsService.getCitizenDashboard();
      setDashboard(data);
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    loadDashboard();
  }, [loadDashboard]);

  const handleWithdraw = async (reason) => {
    if (!withdrawTarget) return;
    setWithdrawing(true);
    try {
      await complaintService.withdraw(withdrawTarget.tracking_code, reason);
      toast.success(`Complaint ${withdrawTarget.tracking_code} withdrawn.`);
      setWithdrawTarget(null);
      await loadDashboard();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setWithdrawing(false);
    }
  };

  const stats = dashboard?.stats || {
    total: 0,
    in_progress: 0,
    resolved: 0,
    pending_review: 0,
    rejected: 0,
    withdrawn: 0,
  };
  const recent = dashboard?.recent_complaints || [];

  return (
    <DashboardLayout
      title="Citizen Dashboard"
      subtitle="Report, verify, and track your Kuppam civic grievances"
      navItems={CITIZEN_NAV_ITEMS}
      headerAction={
        <Link
          to="/report"
          className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark transition-colors"
        >
          <FilePlus2 className="w-4 h-4" />
          <span className="hidden sm:inline">Register Complaint</span>
        </Link>
      }
    >
      <div className="space-y-6">
        <div className="rounded-2xl bg-gradient-to-r from-navy via-[#132944] to-[#0f4c55] text-white p-6 flex flex-col sm:flex-row sm:items-center justify-between gap-6 shadow-card">
          <div className="space-y-2">
            <div className="inline-flex items-center gap-1.5 text-xs font-semibold text-civic-cyan">
              <Sparkles className="w-3.5 h-3.5" />
              Kuppam Citizen Portal
            </div>
            <h2 className="font-heading text-2xl sm:text-3xl font-bold">
              Hello, {user?.full_name?.split(' ')[0] || 'Citizen'}!
            </h2>
            <p className="text-sm text-slate-200 max-w-lg">
              Submit civic grievances with GPS location and photo evidence, track updates, withdraw
              eligible complaints, or verify completed resolutions.
            </p>
          </div>
          <div className="w-40 sm:w-44 shrink-0 rounded-xl overflow-hidden bg-white/10 p-1.5 border border-white/20">
            <div className="aspect-[238/148] rounded-lg overflow-hidden bg-navy">
              <img
                src="/images/temple.jpg"
                alt="Kuppam regional landmark"
                className="w-full h-full object-contain"
              />
            </div>
          </div>
        </div>

        {error && <ErrorBanner message={error} onRetry={loadDashboard} />}

        {loading ? (
          <LoadingState message="Loading your complaint statistics..." />
        ) : (
          <>
            <div className="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-4">
              <StatCard icon={FileText} label="Total" value={stats.total} accent="blue" />
              <StatCard icon={Sparkles} label="Pending" value={stats.pending_review} accent="purple" />
              <StatCard icon={Clock} label="In Progress" value={stats.in_progress} accent="amber" />
              <StatCard icon={CheckCircle2} label="Resolved" value={stats.resolved} accent="green" />
              <StatCard icon={XCircle} label="Rejected" value={stats.rejected ?? 0} accent="amber" />
              <StatCard icon={Ban} label="Withdrawn" value={stats.withdrawn ?? 0} accent="cyan" />
            </div>

            <section className="space-y-4">
              <div className="flex items-center justify-between">
                <h3 className="font-heading text-lg font-bold text-navy">Recent Complaints</h3>
                <Link
                  to="/my-complaints"
                  className="text-sm font-semibold text-civic-teal hover:underline inline-flex items-center gap-1"
                >
                  View All <ArrowRight className="w-4 h-4" />
                </Link>
              </div>

              {recent.length === 0 ? (
                <EmptyState
                  icon={FilePlus2}
                  title="No complaints submitted yet"
                  description="Start helping improve Kuppam by submitting your first grievance with location and photo evidence."
                  action={
                    <Link
                      to="/report"
                      className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
                    >
                      Submit Your First Complaint
                    </Link>
                  }
                />
              ) : (
                <div className="space-y-3">
                  {recent.map((c) => {
                    const canWithdraw = !['resolved', 'rejected', 'withdrawn'].includes(c.status);
                    return (
                      <div
                        key={c.id}
                        className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-col sm:flex-row sm:items-center gap-4 hover:border-civic-teal/50 transition-colors"
                      >
                        <Link to={`/complaints/${c.tracking_code}`} className="shrink-0">
                          {c.image_url ? (
                            <AuthImage
                              src={c.image_url}
                              alt={c.title}
                              className="w-20 h-16 rounded-xl object-cover bg-slate-100 border border-slate-200"
                            />
                          ) : (
                            <div className="w-20 h-16 rounded-xl bg-slate-100 border border-slate-200 flex items-center justify-center text-slate-400">
                              <FileText className="w-6 h-6" />
                            </div>
                          )}
                        </Link>

                        <Link to={`/complaints/${c.tracking_code}`} className="flex-1 min-w-0">
                          <div className="flex flex-wrap items-center gap-2">
                            <span className="font-mono text-xs font-bold text-civic-teal">
                              #{c.tracking_code}
                            </span>
                            <span className="text-xs text-slate-400">·</span>
                            <span className="text-xs font-medium text-slate-500">{c.category}</span>
                          </div>
                          <div className="font-heading font-semibold text-navy truncate mt-0.5">
                            {c.title}
                          </div>
                          <div className="text-xs text-slate-400 mt-0.5">
                            Submitted {formatRelativeTime(c.created_at)}
                            {c.department_name ? ` · ${c.department_name}` : ''}
                            {c.sla_deadline_at && !['resolved', 'rejected', 'withdrawn'].includes(c.status)
                              ? ` · Due ${new Date(c.sla_deadline_at).toLocaleDateString()}`
                              : ''}
                          </div>
                        </Link>

                        <div className="flex flex-wrap items-center gap-2 shrink-0">
                          <SlaBadge complaint={c} compact />
                          <PriorityBadge priority={c.priority} />
                          <StatusBadge status={c.status} />
                          {c.requires_citizen_confirmation && (
                            <span className="px-2 py-0.5 rounded-full text-[10px] font-semibold bg-amber-100 text-amber-800 border border-amber-200">
                              Confirm Resolution
                            </span>
                          )}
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
                      </div>
                    );
                  })}
                </div>
              )}
            </section>
          </>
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
