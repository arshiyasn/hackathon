import { useState } from 'react';
import { LayoutDashboard, Loader2, Mail, MapPin, Phone, Shield, User } from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { ErrorBanner } from '../../components/common/States';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authService } from '../../services/authService';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function ProfilePage() {
  const { user, setUser } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleSave = async (e) => {
    e.preventDefault();
    setError('');
    setSaving(true);
    try {
      const res = await authService.updateProfile(form);
      setUser(res.user);
      toast.success('Profile updated successfully.');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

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

  return (
    <DashboardLayout
      title="My Profile"
      subtitle="Manage your CivicFix AI account details"
      navItems={sidebarNav}
    >
      <div className="max-w-2xl space-y-6">
        <div className="bg-white rounded-card border border-civic-border shadow-card p-6 flex items-center gap-4">
          <div className="w-16 h-16 rounded-2xl bg-gradient-to-br from-civic-teal to-civic-purple text-white font-heading text-2xl font-bold flex items-center justify-center shrink-0">
            {(user?.full_name || 'U').charAt(0).toUpperCase()}
          </div>
          <div>
            <h2 className="font-heading text-xl font-bold text-navy">{user?.full_name}</h2>
            <div className="flex flex-wrap items-center gap-3 text-xs text-slate-500 mt-1">
              <span className="inline-flex items-center gap-1">
                <Mail className="w-3.5 h-3.5" /> {user?.email}
              </span>
              <span className="inline-flex items-center gap-1 capitalize font-semibold text-civic-teal">
                <Shield className="w-3.5 h-3.5" /> {user?.role}
              </span>
            </div>
            <div className="text-xs text-slate-400 mt-1">
              Member since {formatDate(user?.created_at)}
            </div>
          </div>
        </div>

        {error && <ErrorBanner message={error} />}

        <form
          onSubmit={handleSave}
          className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4"
        >
          <h3 className="font-heading font-semibold text-navy text-base">Update Personal Info</h3>
          <div>
            <label className="block text-sm font-medium text-navy mb-1">Full Name</label>
            <div className="relative">
              <User className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="text"
                required
                minLength={2}
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>
          </div>

          <div>
            <label className="block text-sm font-medium text-navy mb-1">Phone Number</label>
            <div className="relative">
              <Phone className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
              <input
                type="tel"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91 98480 00000"
                className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>
          </div>

          <div className="pt-2 flex justify-end">
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-2 px-6 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60"
            >
              {saving && <Loader2 className="w-4 h-4 animate-spin" />}
              {saving ? 'Saving...' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </DashboardLayout>
  );
}
