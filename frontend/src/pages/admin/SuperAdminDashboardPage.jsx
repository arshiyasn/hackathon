import { useCallback, useEffect, useState } from 'react';
import {
  Building2,
  CheckCircle2,
  FileText,
  Globe2,
  LayoutDashboard,
  Loader2,
  Plus,
  RefreshCw,
  ShieldAlert,
  ShieldCheck,
  Users,
} from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { SlaMonitoringSection } from '../../components/admin/SlaMonitoringSection';
import { StatCard } from '../../components/common/StatCard';
import { ErrorBanner, LoadingState } from '../../components/common/States';
import { regionService } from '../../services/regionService';
import { useToast } from '../../context/ToastContext';
import { ANDHRA_PRADESH_DISTRICTS } from '../../utils/constants';
import { extractErrorMessage, formatDateTime } from '../../utils/formatters';

export function SuperAdminDashboardPage() {
  const toast = useToast();
  const [tab, setTab] = useState('overview');
  const [overview, setOverview] = useState(null);
  const [municipalities, setMunicipalities] = useState([]);
  const [apDistricts, setApDistricts] = useState(ANDHRA_PRADESH_DISTRICTS);
  const [admins, setAdmins] = useState([]);
  const [auditLogs, setAuditLogs] = useState([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const [muniForm, setMuniForm] = useState({
    name: '',
    code: '',
    municipality_type: 'municipality',
    district: '',
    city: '',
    center_lat: '',
    center_lng: '',
    radius_km: '15',
    contact_email: '',
  });
  const [wardForm, setWardForm] = useState({ municipality_id: '', name: '', zone_type: 'ward' });
  const [adminForm, setAdminForm] = useState({
    full_name: '',
    email: '',
    phone: '',
    designation: 'Municipal Administrator',
    municipality_ids: [],
  });
  const [createdTempPassword, setCreatedTempPassword] = useState(null);
  const [assignPermForm, setAssignPermForm] = useState({ admin_id: '', municipality_id: '' });

  const loadAll = useCallback(async () => {
    setLoading(true);
    setError('');
    try {
      const [ov, munis, adm, logs, hier] = await Promise.all([
        regionService.getSuperAdminOverview(),
        regionService.saListMunicipalities(),
        regionService.saListAdmins(),
        regionService.saListAuditLogs(),
        regionService.getHierarchy({ include_wards: 0 }),
      ]);
      setOverview(ov);
      setMunicipalities(munis);
      setAdmins(adm);
      setAuditLogs(logs);
      setApDistricts(
        Array.isArray(hier?.districts) && hier.districts.length === 26
          ? hier.districts
          : ANDHRA_PRADESH_DISTRICTS
      );
      if (munis.length && !wardForm.municipality_id) {
        setWardForm((prev) => ({ ...prev, municipality_id: String(munis[0].id) }));
      }
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setLoading(false);
    }
  }, [wardForm.municipality_id]);

  useEffect(() => {
    loadAll();
  }, [loadAll]);

  const handleCreateMunicipality = async (e) => {
    e.preventDefault();
    setBusy(true);
    try {
      await regionService.saCreateMunicipality({
        ...muniForm,
        center_lat: Number(muniForm.center_lat),
        center_lng: Number(muniForm.center_lng),
        radius_km: Number(muniForm.radius_km || 15),
        seed_default_departments: true,
      });
      toast.success(`Municipality '${muniForm.name}' onboarded successfully.`);
      setMuniForm({
        name: '', code: '', municipality_type: 'municipality',
        district: '', city: '', center_lat: '', center_lng: '', radius_km: '15',
        contact_email: '',
      });
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleCreateWard = async (e) => {
    e.preventDefault();
    if (!wardForm.municipality_id) return;
    setBusy(true);
    try {
      await regionService.saCreateWard(Number(wardForm.municipality_id), {
        name: wardForm.name.trim(),
        zone_type: wardForm.zone_type,
      });
      toast.success('Ward/zone added successfully.');
      setWardForm((prev) => ({ ...prev, name: '' }));
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleCreateAdmin = async (e) => {
    e.preventDefault();
    if (!adminForm.municipality_ids.length) {
      toast.error('Select at least one authorized municipality.');
      return;
    }
    setBusy(true);
    setCreatedTempPassword(null);
    try {
      const res = await regionService.saCreateAdmin({
        ...adminForm,
        municipality_ids: adminForm.municipality_ids.map(Number),
      });
      setCreatedTempPassword({ email: res.admin.email, password: res.temporary_password });
      toast.success('Municipal administrator account created.');
      setAdminForm({
        full_name: '', email: '', phone: '', designation: 'Municipal Administrator', municipality_ids: [],
      });
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const handleAssignRegion = async (e) => {
    e.preventDefault();
    if (!assignPermForm.admin_id || !assignPermForm.municipality_id) return;
    setBusy(true);
    try {
      await regionService.saAssignAdminRegion(Number(assignPermForm.admin_id), {
        municipality_id: Number(assignPermForm.municipality_id),
      });
      toast.success('Region access granted.');
      setAssignPermForm({ admin_id: '', municipality_id: '' });
      await loadAll();
    } catch (err) {
      toast.error(extractErrorMessage(err));
    } finally {
      setBusy(false);
    }
  };

  const navItems = [
    { label: 'Platform Overview', icon: LayoutDashboard, active: tab === 'overview', onClick: () => setTab('overview') },
    { label: 'SLA Monitoring', icon: ShieldAlert, active: tab === 'sla', onClick: () => setTab('sla') },
    { label: 'Municipalities', icon: Building2, active: tab === 'municipalities', onClick: () => setTab('municipalities') },
    { label: 'Regional Admins', icon: ShieldCheck, active: tab === 'admins', onClick: () => setTab('admins') },
    { label: 'Platform Audit Logs', icon: FileText, active: tab === 'audit', onClick: () => setTab('audit') },
  ];

  const kpis = overview?.kpis || {};

  return (
    <DashboardLayout
      title="Platform Super Administrator"
      subtitle="Onboard municipalities, configure geographical boundaries, and govern regional administrator access"
      navItems={navItems}
      headerAction={
        <button
          type="button"
          onClick={loadAll}
          className="inline-flex items-center gap-1.5 px-4 py-2 rounded-xl text-sm font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
        >
          <RefreshCw className="w-4 h-4" />
          Refresh
        </button>
      }
    >
      <div className="space-y-6">
        {error && <ErrorBanner message={error} onRetry={loadAll} />}

        {loading ? (
          <LoadingState message="Loading platform administration data..." />
        ) : (
          <>
            {tab === 'overview' && (
              <div className="space-y-6">
                <div className="grid grid-cols-2 lg:grid-cols-4 gap-4">
                  <StatCard icon={Building2} label="Active Municipalities" value={kpis.active_municipalities ?? 0} accent="blue" />
                  <StatCard icon={FileText} label="Total Complaints" value={kpis.total_complaints ?? 0} accent="teal" />
                  <StatCard icon={CheckCircle2} label="Platform Resolution" value={`${kpis.resolution_rate ?? 0}%`} accent="green" />
                  <StatCard icon={Users} label="Regional Admins" value={kpis.total_admins ?? 0} accent="purple" />
                </div>

                <div className="bg-white rounded-card border border-civic-border shadow-card p-6">
                  <h2 className="font-heading font-bold text-navy text-base mb-4">Onboarded Municipalities</h2>
                  <div className="overflow-x-auto">
                    <table className="w-full text-sm">
                      <thead>
                        <tr className="text-left text-xs uppercase text-slate-500 border-b border-slate-200">
                          <th className="py-2.5 pr-4">Municipality</th>
                          <th className="py-2.5 pr-4">Location</th>
                          <th className="py-2.5 pr-4">Code</th>
                          <th className="py-2.5 pr-4">Radius</th>
                          <th className="py-2.5 pr-4">Complaints</th>
                          <th className="py-2.5 pr-4">Depts</th>
                          <th className="py-2.5 pr-4">Citizens</th>
                          <th className="py-2.5">Status</th>
                        </tr>
                      </thead>
                      <tbody className="divide-y divide-slate-100">
                        {municipalities.map((m) => (
                          <tr key={m.id} className="hover:bg-slate-50">
                            <td className="py-3 pr-4 font-semibold text-navy">{m.name}</td>
                            <td className="py-3 pr-4 text-slate-600 text-xs">{[m.city, m.state, m.country].filter(Boolean).join(', ')}</td>
                            <td className="py-3 pr-4 font-mono text-xs text-civic-teal font-bold">{m.code}</td>
                            <td className="py-3 pr-4 text-xs">{m.radius_km} km</td>
                            <td className="py-3 pr-4 font-semibold">{m.stats?.total_complaints ?? 0}</td>
                            <td className="py-3 pr-4">{m.stats?.total_departments ?? 0}</td>
                            <td className="py-3 pr-4">{m.stats?.total_citizens ?? 0}</td>
                            <td className="py-3">
                              <span className={`px-2 py-0.5 rounded-full text-[11px] font-semibold ${m.is_active ? 'bg-emerald-100 text-emerald-700' : 'bg-slate-200 text-slate-600'}`}>
                                {m.is_active ? 'Active' : 'Inactive'}
                              </span>
                            </td>
                          </tr>
                        ))}
                      </tbody>
                    </table>
                  </div>
                </div>
              </div>
            )}

            {tab === 'sla' && <SlaMonitoringSection isSuperAdmin />}

            {tab === 'municipalities' && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <form
                  onSubmit={handleCreateMunicipality}
                  className="lg:col-span-6 bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3.5 h-fit"
                >
                  <h2 className="font-heading font-bold text-navy text-base flex items-center gap-2">
                    <Plus className="w-4 h-4 text-civic-teal" />
                    Onboard New Municipality
                  </h2>
                  <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                    <input
                      required placeholder="Municipality Name" value={muniForm.name}
                      onChange={(e) => setMuniForm({ ...muniForm, name: e.target.value })}
                      className="sm:col-span-2 rounded-xl border border-slate-300 px-3 py-2 text-sm"
                    />
                    <input
                      required placeholder="Code (e.g. CHE)" maxLength={12} value={muniForm.code}
                      onChange={(e) => setMuniForm({ ...muniForm, code: e.target.value.toUpperCase() })}
                      className="rounded-xl border border-slate-300 px-3 py-2 text-sm font-mono uppercase"
                    />
                  </div>
                  <div className="grid grid-cols-1 sm:grid-cols-2 gap-3">
                    <select required value={muniForm.district} onChange={(e) => setMuniForm({ ...muniForm, district: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white">
                      <option value="">Select Andhra Pradesh District</option>
                      {apDistricts.map((d) => <option key={d} value={d}>{d}</option>)}
                    </select>
                    <input required placeholder="City / Town" value={muniForm.city} onChange={(e) => setMuniForm({ ...muniForm, city: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                  </div>
                  <div className="grid grid-cols-3 gap-3">
                    <input required type="number" step="any" placeholder="Center Lat" value={muniForm.center_lat} onChange={(e) => setMuniForm({ ...muniForm, center_lat: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                    <input required type="number" step="any" placeholder="Center Lng" value={muniForm.center_lng} onChange={(e) => setMuniForm({ ...muniForm, center_lng: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                    <input required type="number" step="any" min="1" placeholder="Radius (km)" value={muniForm.radius_km} onChange={(e) => setMuniForm({ ...muniForm, radius_km: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                  </div>
                  <input type="email" placeholder="Official Contact Email" value={muniForm.contact_email} onChange={(e) => setMuniForm({ ...muniForm, contact_email: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                  <button type="submit" disabled={busy} className="w-full py-2.5 rounded-xl bg-civic-teal text-white font-semibold text-sm hover:bg-civic-teal-dark inline-flex items-center justify-center gap-2">
                    {busy && <Loader2 className="w-4 h-4 animate-spin" />}
                    Onboard Municipality & Seed Departments
                  </button>
                </form>

                <div className="lg:col-span-6 space-y-6">
                  <form onSubmit={handleCreateWard} className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                    <h3 className="font-heading font-bold text-navy text-base">Add Ward / Zone / Locality</h3>
                    <select value={wardForm.municipality_id} onChange={(e) => setWardForm({ ...wardForm, municipality_id: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white">
                      {municipalities.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                    </select>
                    <div className="grid grid-cols-3 gap-2">
                      <input required placeholder="e.g. Ward 11 - Lakeview" value={wardForm.name} onChange={(e) => setWardForm({ ...wardForm, name: e.target.value })} className="col-span-2 rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                      <select value={wardForm.zone_type} onChange={(e) => setWardForm({ ...wardForm, zone_type: e.target.value })} className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white">
                        <option value="ward">Ward</option>
                        <option value="zone">Zone</option>
                        <option value="locality">Locality</option>
                      </select>
                    </div>
                    <button type="submit" disabled={busy} className="px-5 py-2 rounded-xl bg-navy text-white text-sm font-semibold hover:bg-navy-light">
                      Add Ward / Zone
                    </button>
                  </form>

                  <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                    <h3 className="font-heading font-bold text-navy text-base">Configured Jurisdictions</h3>
                    <div className="space-y-2.5 max-h-80 overflow-y-auto">
                      {municipalities.map((m) => (
                        <div key={m.id} className="rounded-xl border border-slate-200 p-3 text-xs space-y-1">
                          <div className="flex items-center justify-between">
                            <span className="font-bold text-navy">{m.name} ({m.code})</span>
                            <span className="text-slate-500">{m.wards?.length || 0} wards</span>
                          </div>
                          <div className="text-slate-500">
                            Center: {m.center_lat}, {m.center_lng} · Radius: {m.radius_km} km
                          </div>
                          <div className="text-slate-400">
                            Postal codes: {(m.postal_codes || []).join(', ') || 'Any'}
                          </div>
                        </div>
                      ))}
                    </div>
                  </div>
                </div>
              </div>
            )}

            {tab === 'admins' && (
              <div className="grid grid-cols-1 lg:grid-cols-12 gap-6">
                <div className="lg:col-span-5 space-y-5">
                  <form onSubmit={handleCreateAdmin} className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                    <h2 className="font-heading font-bold text-navy text-base">Create Municipal Admin</h2>
                    {createdTempPassword && (
                      <div className="rounded-xl bg-emerald-50 border border-emerald-200 p-3 text-xs text-emerald-900 space-y-1">
                        <div className="font-bold">Temporary Credentials Created (Copy Now)</div>
                        <div>Email: <span className="font-mono">{createdTempPassword.email}</span></div>
                        <div>Password: <span className="font-mono font-bold">{createdTempPassword.password}</span></div>
                      </div>
                    )}
                    <input required placeholder="Full Name" value={adminForm.full_name} onChange={(e) => setAdminForm({ ...adminForm, full_name: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                    <input required type="email" placeholder="Official Email" value={adminForm.email} onChange={(e) => setAdminForm({ ...adminForm, email: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                    <input placeholder="Phone (optional)" value={adminForm.phone} onChange={(e) => setAdminForm({ ...adminForm, phone: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm" />
                    <div>
                      <label className="block text-xs font-semibold text-navy mb-1">Assign Authorized Municipalities</label>
                      <div className="space-y-1.5 max-h-40 overflow-y-auto border border-slate-200 rounded-xl p-2.5">
                        {municipalities.map((m) => (
                          <label key={m.id} className="flex items-center gap-2 text-xs text-slate-700 cursor-pointer">
                            <input
                              type="checkbox"
                              checked={adminForm.municipality_ids.includes(String(m.id))}
                              onChange={(e) => {
                                const val = String(m.id);
                                setAdminForm((prev) => ({
                                  ...prev,
                                  municipality_ids: e.target.checked
                                    ? [...prev.municipality_ids, val]
                                    : prev.municipality_ids.filter((x) => x !== val),
                                }));
                              }}
                            />
                            {m.name} ({m.code})
                          </label>
                        ))}
                      </div>
                    </div>
                    <button type="submit" disabled={busy} className="w-full py-2.5 rounded-xl bg-civic-teal text-white text-sm font-semibold hover:bg-civic-teal-dark">
                      Create Regional Administrator
                    </button>
                  </form>

                  <form onSubmit={handleAssignRegion} className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                    <h3 className="font-heading font-bold text-navy text-sm">Grant Additional Region Access</h3>
                    <select required value={assignPermForm.admin_id} onChange={(e) => setAssignPermForm({ ...assignPermForm, admin_id: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white">
                      <option value="">Select Administrator</option>
                      {admins.filter((a) => a.role === 'admin').map((a) => (
                        <option key={a.id} value={a.id}>{a.full_name} ({a.email})</option>
                      ))}
                    </select>
                    <select required value={assignPermForm.municipality_id} onChange={(e) => setAssignPermForm({ ...assignPermForm, municipality_id: e.target.value })} className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white">
                      <option value="">Select Municipality</option>
                      {municipalities.map((m) => <option key={m.id} value={m.id}>{m.name}</option>)}
                    </select>
                    <button type="submit" disabled={busy} className="px-4 py-2 rounded-xl bg-navy text-white text-xs font-semibold">
                      Assign Region
                    </button>
                  </form>
                </div>

                <div className="lg:col-span-7 bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
                  <h2 className="font-heading font-bold text-navy text-base">Administrator Directory & Permissions</h2>
                  <div className="space-y-3">
                    {admins.map((a) => (
                      <div key={a.id} className="rounded-xl border border-slate-200 p-4 space-y-2 text-xs">
                        <div className="flex flex-wrap items-center justify-between gap-2">
                          <div>
                            <div className="font-bold text-navy text-sm">{a.full_name}</div>
                            <div className="text-slate-500">{a.email}</div>
                          </div>
                          <div className="flex items-center gap-2">
                            <span className="px-2 py-0.5 rounded-full bg-navy/10 text-navy font-semibold uppercase">
                              {a.role.replace('_', ' ')}
                            </span>
                            {a.role === 'admin' && (
                              <button
                                type="button"
                                onClick={async () => {
                                  await regionService.saToggleAdminStatus(a.id, !a.is_active);
                                  await loadAll();
                                }}
                                className="px-2.5 py-1 rounded-lg border border-slate-300 font-semibold hover:bg-slate-50"
                              >
                                {a.is_active ? 'Deactivate' : 'Activate'}
                              </button>
                            )}
                          </div>
                        </div>
                        <div className="flex flex-wrap gap-1.5">
                          {a.role === 'super_admin' ? (
                            <span className="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-cyan-50 text-cyan-800 font-semibold">
                              <Globe2 className="w-3 h-3" /> All Municipalities (Platform-Wide)
                            </span>
                          ) : (a.authorized_regions || []).length === 0 ? (
                            <span className="text-red-600">No regions assigned</span>
                          ) : (
                            (a.authorized_regions || []).map((p) => (
                              <span key={p.id} className="inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-teal-50 border border-teal-200 text-teal-900 font-medium">
                                {p.municipality_name || p.name}
                                <button
                                  type="button"
                                  onClick={async () => {
                                    await regionService.saRevokeAdminRegion(a.id, p.id);
                                    await loadAll();
                                  }}
                                  className="text-red-600 font-bold hover:text-red-800"
                                  title="Revoke permission"
                                >
                                  ×
                                </button>
                              </span>
                            ))
                          )}
                        </div>
                      </div>
                    ))}
                  </div>
                </div>
              </div>
            )}

            {tab === 'audit' && (
              <div className="bg-white rounded-card border border-civic-border shadow-card p-6">
                <h2 className="font-heading font-bold text-navy text-base mb-4">Platform Audit Logs</h2>
                <div className="overflow-x-auto">
                  <table className="w-full text-xs">
                    <thead>
                      <tr className="text-left uppercase text-slate-500 border-b border-slate-200">
                        <th className="py-2 pr-3">Time</th>
                        <th className="py-2 pr-3">Actor</th>
                        <th className="py-2 pr-3">Action</th>
                        <th className="py-2 pr-3">Entity</th>
                        <th className="py-2">Details</th>
                      </tr>
                    </thead>
                    <tbody className="divide-y divide-slate-100">
                      {auditLogs.map((log) => (
                        <tr key={log.id} className="hover:bg-slate-50">
                          <td className="py-2 pr-3 whitespace-nowrap text-slate-500">{formatDateTime(log.created_at)}</td>
                          <td className="py-2 pr-3 font-medium text-navy">{log.actor_name} ({log.actor_role})</td>
                          <td className="py-2 pr-3 font-mono text-civic-teal">{log.action}</td>
                          <td className="py-2 pr-3">{log.entity_type} #{log.entity_id}</td>
                          <td className="py-2 font-mono text-slate-500 max-w-xs truncate">{JSON.stringify(log.details)}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              </div>
            )}
          </>
        )}
      </div>
    </DashboardLayout>
  );
}
