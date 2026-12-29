import { useMemo, useState } from 'react';
import {
  Check,
  Copy,
  Edit3,
  KeyRound,
  Plus,
  Power,
  Search,
  UserPlus,
  Users,
  X,
} from 'lucide-react';
import { staffService } from '../../services/staffService';
import { useToast } from '../../context/ToastContext';
import { EmptyState, ErrorBanner } from '../common/States';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

function StaffFormModal({ mode, staffMember, departments, onClose, onSaved }) {
  const [form, setForm] = useState({
    full_name: staffMember?.full_name || '',
    email: staffMember?.email || '',
    phone: staffMember?.phone || '',
    department_id: staffMember?.department_id || departments?.[0]?.id || '',
    designation: staffMember?.designation || '',
    temporary_password: '',
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');

  const handleSubmit = async (e) => {
    e.preventDefault();
    setError('');
    if (!form.department_id) {
      setError('Please assign a department.');
      return;
    }
    setSaving(true);
    try {
      if (mode === 'create') {
        const res = await staffService.create(form);
        onSaved({ mode: 'create', staff: res.staff, temporary_password: res.temporary_password });
      } else {
        const res = await staffService.update(staffMember.id, {
          full_name: form.full_name.trim(),
          phone: form.phone.trim() || null,
          department_id: Number(form.department_id),
          designation: form.designation.trim(),
        });
        onSaved({ mode: 'edit', staff: res.staff });
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-lg w-full overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-navy text-white flex items-center justify-between">
          <div>
            <h3 className="font-heading font-bold text-base">
              {mode === 'create' ? 'Add Municipal Staff / Officer' : 'Edit Staff Account'}
            </h3>
            <p className="text-xs text-slate-300">
              {mode === 'create'
                ? 'Account is created strictly with the officer role.'
                : staffMember?.email}
            </p>
          </div>
          <button type="button" onClick={onClose} className="text-slate-300 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <form onSubmit={handleSubmit} className="p-6 space-y-4">
          {error && <ErrorBanner message={error} />}

          <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-navy mb-1">Full Name *</label>
              <input
                type="text"
                required
                minLength={2}
                value={form.full_name}
                onChange={(e) => setForm({ ...form, full_name: e.target.value })}
                placeholder="e.g. Ramesh Kumar"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-navy mb-1">Official Email *</label>
              <input
                type="email"
                required
                disabled={mode === 'edit'}
                value={form.email}
                onChange={(e) => setForm({ ...form, email: e.target.value })}
                placeholder="officer@kuppam.civicfix.in"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm disabled:bg-slate-100 disabled:text-slate-500 focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-navy mb-1">Phone Number</label>
              <input
                type="tel"
                value={form.phone}
                onChange={(e) => setForm({ ...form, phone: e.target.value })}
                placeholder="+91-98480-00000"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>

            <div>
              <label className="block text-xs font-semibold text-navy mb-1">Designation *</label>
              <input
                type="text"
                required
                minLength={2}
                value={form.designation}
                onChange={(e) => setForm({ ...form, designation: e.target.value })}
                placeholder="e.g. Field Inspector"
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              />
            </div>

            <div className="sm:col-span-2">
              <label className="block text-xs font-semibold text-navy mb-1">Assigned Department *</label>
              <select
                required
                value={form.department_id}
                onChange={(e) => setForm({ ...form, department_id: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
              >
                <option value="">Select department</option>
                {departments.filter((d) => d.is_active).map((d) => (
                  <option key={d.id} value={d.id}>{d.name}</option>
                ))}
              </select>
            </div>

            {mode === 'create' && (
              <div className="sm:col-span-2">
                <label className="block text-xs font-semibold text-navy mb-1">
                  Temporary Password (Optional)
                </label>
                <input
                  type="text"
                  minLength={8}
                  value={form.temporary_password}
                  onChange={(e) => setForm({ ...form, temporary_password: e.target.value })}
                  placeholder="Leave blank to auto-generate a secure password"
                  className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                />
                <p className="text-[11px] text-slate-500 mt-1">
                  Password is hashed before storage and shown once after creation.
                </p>
              </div>
            )}
          </div>

          <div className="flex justify-end gap-2 pt-2">
            <button
              type="button"
              onClick={onClose}
              className="px-4 py-2 rounded-xl text-sm font-medium text-slate-600 hover:bg-slate-100"
            >
              Cancel
            </button>
            <button
              type="submit"
              disabled={saving}
              className="inline-flex items-center gap-1.5 px-5 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-50"
            >
              <Plus className="w-4 h-4" />
              {saving ? 'Saving...' : mode === 'create' ? 'Create Staff Account' : 'Save Changes'}
            </button>
          </div>
        </form>
      </div>
    </div>
  );
}

function TempPasswordModal({ info, onClose }) {
  const [copied, setCopied] = useState(false);
  if (!info) return null;

  const handleCopy = async () => {
    try {
      await navigator.clipboard.writeText(info.temporary_password);
      setCopied(true);
      setTimeout(() => setCopied(false), 2000);
    } catch {
      // ignore clipboard errors in restricted browsers
    }
  };

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-4 bg-navy/60 backdrop-blur-xs">
      <div className="bg-white rounded-2xl shadow-elevated max-w-md w-full overflow-hidden border border-civic-border">
        <div className="px-6 py-4 bg-emerald-700 text-white flex items-center justify-between">
          <div>
            <h3 className="font-heading font-bold text-base">Temporary Credentials Ready</h3>
            <p className="text-xs text-emerald-100">{info.staff?.full_name}</p>
          </div>
          <button type="button" onClick={onClose} className="text-emerald-100 hover:text-white">
            <X className="w-5 h-5" />
          </button>
        </div>

        <div className="p-6 space-y-4">
          <p className="text-sm text-slate-600 leading-relaxed">
            Share this temporary password securely with <strong>{info.staff?.email}</strong>. It is
            hashed in the database and <strong>will not be shown again</strong> after you close this dialog.
          </p>

          <div className="rounded-xl bg-slate-100 border border-slate-300 p-3 flex items-center justify-between gap-2">
            <code className="font-mono font-bold text-sm text-navy break-all">
              {info.temporary_password}
            </code>
            <button
              type="button"
              onClick={handleCopy}
              className="inline-flex items-center gap-1 px-3 py-1.5 rounded-lg text-xs font-semibold bg-white border border-slate-300 text-navy hover:bg-slate-50 shrink-0"
            >
              {copied ? <Check className="w-3.5 h-3.5 text-emerald-600" /> : <Copy className="w-3.5 h-3.5" />}
              {copied ? 'Copied' : 'Copy'}
            </button>
          </div>

          <div className="text-xs text-amber-800 bg-amber-50 border border-amber-200 rounded-xl p-3">
            Assigned role: <strong>Municipal Staff / Officer</strong> (redirected to <code>/officer</code> on login).
          </div>

          <div className="flex justify-end">
            <button
              type="button"
              onClick={onClose}
              className="px-5 py-2 rounded-xl text-sm font-semibold text-white bg-navy hover:bg-navy-light"
            >
              Done
            </button>
          </div>
        </div>
      </div>
    </div>
  );
}

export function StaffManagementSection({ staffList, departments, onRefresh }) {
  const toast = useToast();
  const [search, setSearch] = useState('');
  const [deptFilter, setDeptFilter] = useState('');
  const [statusFilter, setStatusFilter] = useState('');

  const [modalState, setModalState] = useState(null); // { mode: 'create'|'edit', staffMember }
  const [tempPwInfo, setTempPwInfo] = useState(null);
  const [busyId, setBusyId] = useState(null);

  const filteredStaff = useMemo(() => {
    return (staffList || []).filter((s) => {
      if (deptFilter && String(s.department_id || '') !== String(deptFilter)) return false;
      if (statusFilter === 'active' && !s.is_active) return false;
      if (statusFilter === 'inactive' && s.is_active) return false;
      if (search.trim()) {
        const q = search.trim().toLowerCase();
        const hay = `${s.full_name} ${s.email} ${s.phone || ''} ${s.designation || ''} ${s.department_name || ''}`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });
  }, [staffList, search, deptFilter, statusFilter]);

  const handleSaved = async (result) => {
    setModalState(null);
    if (result.mode === 'create') {
      toast.success(`Staff account created for ${result.staff.full_name}.`);
      setTempPwInfo({ staff: result.staff, temporary_password: result.temporary_password });
    } else {
      toast.success(`Updated ${result.staff.full_name}.`);
    }
    await onRefresh();
  };

  const handleToggleStatus = async (officer) => {
    setBusyId(officer.id);
    try {
      await staffService.setStatus(officer.id, !officer.is_active);
      toast.success(
        `${officer.full_name} ${officer.is_active ? 'deactivated' : 'activated'}.`
      );
      await onRefresh();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleResetPassword = async (officer) => {
    setBusyId(officer.id);
    try {
      const res = await staffService.resetPassword(officer.id);
      toast.success(`Generated a new temporary password for ${officer.full_name}.`);
      setTempPwInfo({ staff: res.staff, temporary_password: res.temporary_password });
      await onRefresh();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  const handleQuickDeptChange = async (officer, newDeptId) => {
    if (!newDeptId) return;
    setBusyId(officer.id);
    try {
      await staffService.update(officer.id, { department_id: Number(newDeptId) });
      toast.success(`Department updated for ${officer.full_name}.`);
      await onRefresh();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusyId(null);
    }
  };

  return (
    <div className="space-y-4">
      <div className="flex flex-wrap items-center justify-between gap-3">
        <div>
          <h3 className="font-heading text-lg font-bold text-navy flex items-center gap-2">
            <Users className="w-5 h-5 text-civic-teal" />
            Municipal Staff Management ({staffList?.length || 0})
          </h3>
          <p className="text-xs text-slate-500">
            Create, edit, reassign departments, activate/deactivate officers, or regenerate temporary passwords.
          </p>
        </div>

        <button
          type="button"
          onClick={() => setModalState({ mode: 'create', staffMember: null })}
          className="inline-flex items-center gap-2 px-4 py-2.5 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark shadow-sm"
        >
          <UserPlus className="w-4 h-4" />
          Add Staff
        </button>
      </div>

      {/* Filters */}
      <div className="bg-white rounded-card border border-civic-border shadow-card p-4 flex flex-wrap gap-3">
        <div className="relative flex-1 min-w-[200px]">
          <Search className="w-4 h-4 text-slate-400 absolute left-3 top-1/2 -translate-y-1/2" />
          <input
            type="text"
            value={search}
            onChange={(e) => setSearch(e.target.value)}
            placeholder="Search name, email, phone, designation..."
            className="w-full rounded-xl border border-slate-300 pl-9 pr-3 py-2 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
          />
        </div>
        <select
          value={deptFilter}
          onChange={(e) => setDeptFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Departments</option>
          {departments.map((d) => (
            <option key={d.id} value={d.id}>{d.name}</option>
          ))}
        </select>
        <select
          value={statusFilter}
          onChange={(e) => setStatusFilter(e.target.value)}
          className="rounded-xl border border-slate-300 px-3 py-2 text-sm"
        >
          <option value="">All Statuses</option>
          <option value="active">Active</option>
          <option value="inactive">Inactive</option>
        </select>
      </div>

      {filteredStaff.length === 0 ? (
        <EmptyState
          icon={Users}
          title="No matching staff accounts"
          description="Click Add Staff to provision a municipal officer account."
        />
      ) : (
        <div className="bg-white rounded-card border border-civic-border shadow-card overflow-x-auto">
          <table className="w-full text-sm text-left">
            <thead className="bg-slate-50 border-b border-civic-border text-xs uppercase text-slate-500">
              <tr>
                <th className="px-4 py-3">Staff Member</th>
                <th className="px-4 py-3">Designation</th>
                <th className="px-4 py-3">Department</th>
                <th className="px-4 py-3">Status</th>
                <th className="px-4 py-3">Created</th>
                <th className="px-4 py-3 text-right">Actions</th>
              </tr>
            </thead>
            <tbody className="divide-y divide-slate-100">
              {filteredStaff.map((s) => (
                <tr key={s.id} className="hover:bg-slate-50/70">
                  <td className="px-4 py-3">
                    <div className="font-semibold text-navy">{s.full_name}</div>
                    <div className="text-xs text-slate-500">{s.email}</div>
                    {s.phone && <div className="text-[11px] text-slate-400">{s.phone}</div>}
                  </td>
                  <td className="px-4 py-3 text-xs font-medium text-slate-700">
                    {s.designation || 'Municipal Officer'}
                  </td>
                  <td className="px-4 py-3">
                    <select
                      value={s.department_id || ''}
                      disabled={busyId === s.id}
                      onChange={(e) => handleQuickDeptChange(s, e.target.value)}
                      aria-label={`Department for ${s.full_name}`}
                      className="rounded-lg border border-slate-300 px-2.5 py-1.5 text-xs bg-white focus:outline-none focus:ring-2 focus:ring-civic-teal"
                    >
                      <option value="">All / Unscoped</option>
                      {departments.filter((d) => d.is_active).map((d) => (
                        <option key={d.id} value={d.id}>{d.name}</option>
                      ))}
                    </select>
                  </td>
                  <td className="px-4 py-3">
                    <span
                      className={`inline-flex items-center px-2.5 py-0.5 rounded-full text-xs font-semibold border ${
                        s.is_active
                          ? 'bg-emerald-50 text-emerald-700 border-emerald-200'
                          : 'bg-slate-100 text-slate-500 border-slate-200'
                      }`}
                    >
                      {s.is_active ? 'Active' : 'Inactive'}
                    </span>
                  </td>
                  <td className="px-4 py-3 text-xs text-slate-500 whitespace-nowrap">
                    {formatDate(s.created_at)}
                  </td>
                  <td className="px-4 py-3 text-right whitespace-nowrap">
                    <div className="inline-flex items-center gap-1.5">
                      <button
                        type="button"
                        onClick={() => setModalState({ mode: 'edit', staffMember: s })}
                        title="Edit Staff"
                        className="p-1.5 rounded-lg bg-blue-50 text-blue-700 border border-blue-200 hover:bg-blue-100"
                      >
                        <Edit3 className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={busyId === s.id}
                        onClick={() => handleResetPassword(s)}
                        title="Reset Temporary Password"
                        className="p-1.5 rounded-lg bg-purple-50 text-civic-purple border border-purple-200 hover:bg-purple-100 disabled:opacity-50"
                      >
                        <KeyRound className="w-3.5 h-3.5" />
                      </button>
                      <button
                        type="button"
                        disabled={busyId === s.id}
                        onClick={() => handleToggleStatus(s)}
                        title={s.is_active ? 'Deactivate Staff' : 'Activate Staff'}
                        className={`p-1.5 rounded-lg border disabled:opacity-50 ${
                          s.is_active
                            ? 'bg-amber-50 text-amber-700 border-amber-200 hover:bg-amber-100'
                            : 'bg-emerald-50 text-emerald-700 border-emerald-200 hover:bg-emerald-100'
                        }`}
                      >
                        <Power className="w-3.5 h-3.5" />
                      </button>
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      )}

      {modalState && (
        <StaffFormModal
          mode={modalState.mode}
          staffMember={modalState.staffMember}
          departments={departments}
          onClose={() => setModalState(null)}
          onSaved={handleSaved}
        />
      )}

      {tempPwInfo && (
        <TempPasswordModal info={tempPwInfo} onClose={() => setTempPwInfo(null)} />
      )}
    </div>
  );
}
