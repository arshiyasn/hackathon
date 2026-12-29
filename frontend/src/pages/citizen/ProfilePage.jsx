import { useCallback, useEffect, useState } from 'react';
import { Link } from 'react-router-dom';
import { LayoutDashboard, Loader2, Mail, MapPin, Phone, Shield, User } from 'lucide-react';
import { DashboardLayout } from '../../components/layout/DashboardLayout';
import { ErrorBanner } from '../../components/common/States';
import { CITIZEN_NAV_ITEMS } from './CitizenDashboardPage';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authService } from '../../services/authService';
import { regionService } from '../../services/regionService';
import { ANDHRA_PRADESH_DISTRICTS } from '../../utils/constants';
import { extractErrorMessage, formatDate } from '../../utils/formatters';

export function ProfilePage() {
  const { user, setUser, authorizedRegions } = useAuth();
  const toast = useToast();
  const [form, setForm] = useState({
    full_name: user?.full_name || '',
    phone: user?.phone || '',
  });
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState('');
  const [hierarchy, setHierarchy] = useState({
    districts: ANDHRA_PRADESH_DISTRICTS,
    municipalities: [],
  });
  const [districtMunis, setDistrictMunis] = useState([]);
  const [muniWards, setMuniWards] = useState([]);
  const [loadingMunis, setLoadingMunis] = useState(false);
  const [loadingWards, setLoadingWards] = useState(false);
  const [geoError, setGeoError] = useState('');
  const [changeRequests, setChangeRequests] = useState([]);
  const [relocForm, setRelocForm] = useState({
    district: '',
    new_municipality_id: '',
    new_ward_id: '',
    new_address: '',
    reason: '',
  });
  const [submittingReloc, setSubmittingReloc] = useState(false);
  const [pwForm, setPwForm] = useState({ current_password: '', new_password: '' });
  const [savingPw, setSavingPw] = useState(false);

  const loadRegionData = useCallback(async () => {
    if (user?.role !== 'citizen') return;
    try {
      const [h, reqs] = await Promise.all([
        regionService.getHierarchy({ include_wards: 0 }),
        regionService.getMyRegionChangeRequests(),
      ]);
      setHierarchy({
        districts:
          Array.isArray(h?.districts) && h.districts.length === 26
            ? h.districts
            : ANDHRA_PRADESH_DISTRICTS,
        municipalities: h?.municipalities || [],
      });
      setChangeRequests(reqs || []);
      setGeoError('');
    } catch (err) {
      setGeoError(extractErrorMessage(err, 'Unable to load Andhra Pradesh region data from the server.'));
    }
  }, [user?.role]);

  useEffect(() => {
    loadRegionData();
  }, [loadRegionData]);

  // Dependent API call: District -> Municipalities
  useEffect(() => {
    if (user?.role !== 'citizen' || !relocForm.district) {
      setDistrictMunis([]);
      setMuniWards([]);
      return;
    }
    let active = true;
    setLoadingMunis(true);
    setGeoError('');
    regionService
      .getHierarchy({ district: relocForm.district, include_wards: 0 })
      .then((res) => {
        if (!active) return;
        setDistrictMunis(Array.isArray(res?.municipalities) ? res.municipalities : []);
      })
      .catch((err) => {
        if (!active) return;
        setDistrictMunis([]);
        setGeoError(extractErrorMessage(err, `Failed to load municipalities for ${relocForm.district}.`));
      })
      .finally(() => {
        if (active) setLoadingMunis(false);
      });
    return () => {
      active = false;
    };
  }, [user?.role, relocForm.district]);

  // Dependent API call: Municipality -> Wards
  useEffect(() => {
    if (user?.role !== 'citizen' || !relocForm.new_municipality_id) {
      setMuniWards([]);
      return;
    }
    let active = true;
    setLoadingWards(true);
    setGeoError('');
    regionService
      .getMunicipalityWards(relocForm.new_municipality_id)
      .then((res) => {
        if (!active) return;
        setMuniWards(Array.isArray(res?.wards) ? res.wards : []);
      })
      .catch((err) => {
        if (!active) return;
        setMuniWards([]);
        setGeoError(extractErrorMessage(err, 'Failed to load wards for the selected municipality.'));
      })
      .finally(() => {
        if (active) setLoadingWards(false);
      });
    return () => {
      active = false;
    };
  }, [user?.role, relocForm.new_municipality_id]);

  const districts =
    hierarchy.districts?.length > 0 ? hierarchy.districts : ANDHRA_PRADESH_DISTRICTS;
  const selectedNewMuni = districtMunis.find((m) => String(m.id) === String(relocForm.new_municipality_id));

  const handlePasswordChange = async (e) => {
    e.preventDefault();
    setError('');
    setSavingPw(true);
    try {
      await authService.changePassword(pwForm);
      setPwForm({ current_password: '', new_password: '' });
      setUser({ ...user, must_change_password: false });
      toast.success('Password changed successfully.');
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSavingPw(false);
    }
  };

  const handleSubmitRelocation = async (e) => {
    e.preventDefault();
    setError('');
    if (!relocForm.district) {
      setError('Please select a district.');
      return;
    }
    if (!relocForm.new_municipality_id) {
      setError('Please select a municipality.');
      return;
    }
    if (muniWards.length === 0) {
      setError('Official ward data is not yet configured for this municipality. Please contact an administrator.');
      return;
    }
    if (!relocForm.new_ward_id) {
      setError('Please select a ward.');
      return;
    }
    setSubmittingReloc(true);
    try {
      await regionService.submitRegionChangeRequest({
        new_municipality_id: Number(relocForm.new_municipality_id),
        new_ward_id: Number(relocForm.new_ward_id),
        new_address: relocForm.new_address.trim(),
        reason: relocForm.reason.trim(),
      });
      toast.success('Region change request submitted for administrative verification.');
      setRelocForm({ district: '', new_municipality_id: '', new_ward_id: '', new_address: '', reason: '' });
      await loadRegionData();
    } catch (err) {
      setError(extractErrorMessage(err));
    } finally {
      setSubmittingReloc(false);
    }
  };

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

        {user?.must_change_password && (
          <div className="rounded-xl bg-amber-50 border border-amber-300 px-4 py-3 text-sm text-amber-900">
            <strong>Security Notice:</strong> You signed in with a temporary initial password. Please change your password below before continuing.
          </div>
        )}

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

        <form
          onSubmit={handlePasswordChange}
          className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4"
        >
          <h3 className="font-heading font-semibold text-navy text-base">Change Password</h3>
          <div className="grid grid-cols-1 sm:grid-cols-2 gap-4">
            <div>
              <label className="block text-sm font-medium text-navy mb-1">Current Password</label>
              <input
                type="password"
                required
                value={pwForm.current_password}
                onChange={(e) => setPwForm({ ...pwForm, current_password: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm"
              />
            </div>
            <div>
              <label className="block text-sm font-medium text-navy mb-1">New Password (min 8 chars)</label>
              <input
                type="password"
                required
                minLength={8}
                value={pwForm.new_password}
                onChange={(e) => setPwForm({ ...pwForm, new_password: e.target.value })}
                className="w-full rounded-xl border border-slate-300 px-3 py-2.5 text-sm"
              />
            </div>
          </div>
          <div className="flex justify-end">
            <button
              type="submit"
              disabled={savingPw}
              className="inline-flex items-center gap-2 px-5 py-2.5 rounded-xl text-sm font-semibold text-white bg-navy hover:bg-navy-light disabled:opacity-60"
            >
              {savingPw && <Loader2 className="w-4 h-4 animate-spin" />}
              Update Password
            </button>
          </div>
        </form>

        {user?.role === 'officer' && (
          <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
            <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
              <MapPin className="w-4 h-4 text-civic-teal" />
              Assigned Jurisdiction (Read-Only)
            </h3>
            <div className="grid grid-cols-1 sm:grid-cols-2 gap-3 text-xs">
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">District</div>
                <div className="font-semibold text-navy mt-0.5">{user.district || 'Not assigned'}</div>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Municipality</div>
                <div className="font-semibold text-navy mt-0.5">{user.municipality_name || 'Not assigned'}</div>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Assigned Ward / Service Area</div>
                <div className="font-semibold text-navy mt-0.5">{user.ward_name || 'All wards in assigned department'}</div>
              </div>
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3">
                <div className="text-slate-500">Department</div>
                <div className="font-semibold text-navy mt-0.5">{user.department_name || 'Cross-department'}</div>
              </div>
            </div>
            <p className="text-xs text-slate-500">
              Officer jurisdiction and department assignments are managed exclusively by your authorized municipal administrator.
            </p>
          </div>
        )}

        {user?.role === 'admin' && (
          <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
            <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
              <MapPin className="w-4 h-4 text-civic-teal" />
              Authorized Jurisdictions (Read-Only)
            </h3>
            {(authorizedRegions || []).length === 0 ? (
              <p className="text-xs text-amber-700">
                No districts or municipalities are currently assigned to your account. Contact a platform super-administrator.
              </p>
            ) : (
              <div className="space-y-2">
                {(authorizedRegions || []).map((r) => (
                  <div
                    key={r.municipality_id || r.id}
                    className="rounded-xl bg-slate-50 border border-slate-200 p-3 text-xs flex flex-wrap items-center justify-between gap-2"
                  >
                    <div>
                      <div className="font-semibold text-navy">{r.municipality_name || r.name}</div>
                      <div className="text-slate-500">
                        {r.district ? `${r.district} District, Andhra Pradesh` : 'Andhra Pradesh'}
                      </div>
                    </div>
                    <span className="px-2.5 py-0.5 rounded-full bg-teal-50 border border-teal-200 text-civic-teal font-semibold">
                      {r.all_wards ? 'All Wards' : `${(r.wards || []).length} Authorized Ward(s)`}
                    </span>
                  </div>
                ))}
              </div>
            )}
            <p className="text-xs text-slate-500">
              Regional permissions can only be modified by a platform super-administrator.
            </p>
          </div>
        )}

        {user?.role === 'super_admin' && (
          <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-3">
            <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
              <MapPin className="w-4 h-4 text-civic-teal" />
              Platform-Wide Jurisdiction Access
            </h3>
            <p className="text-xs text-slate-600">
              As a platform super-administrator, you manage administrator accounts, district assignments, and municipality configuration across all 26 Andhra Pradesh districts.
            </p>
            <Link
              to="/super-admin"
              className="inline-flex items-center gap-2 px-4 py-2 rounded-xl text-xs font-semibold text-white bg-civic-teal hover:bg-civic-teal-dark"
            >
              Open Super Admin Console
            </Link>
          </div>
        )}

        {user?.role === 'citizen' && (
          <div className="bg-white rounded-card border border-civic-border shadow-card p-6 space-y-4">
            <div>
              <h3 className="font-heading font-semibold text-navy text-base flex items-center gap-2">
                <MapPin className="w-4 h-4 text-civic-teal" />
                Registered Jurisdiction (Andhra Pradesh)
              </h3>
              <p className="text-xs text-slate-600 mt-1">
                {user?.municipality_name ? (
                  <>
                    Current verified jurisdiction: <strong>{user.municipality_name}</strong>
                    {user.district ? ` · ${user.district} District` : ''}
                    {user.ward_name ? ` · ${user.ward_name}` : ''}
                  </>
                ) : (
                  'No registered municipality assigned yet.'
                )}
              </p>
            </div>

            <form onSubmit={handleSubmitRelocation} className="space-y-3 pt-2 border-t border-slate-100">
              <div className="text-xs font-semibold text-navy">Request Municipality / Ward Change (Permanent Relocation)</div>
              {geoError && (
                <div className="rounded-lg bg-red-50 border border-red-200 px-3 py-2 text-xs text-red-700">
                  {geoError}
                </div>
              )}
              <div className="grid grid-cols-1 sm:grid-cols-3 gap-3">
                <select
                  required
                  value={relocForm.district}
                  onChange={(e) => setRelocForm({ ...relocForm, district: e.target.value, new_municipality_id: '', new_ward_id: '' })}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white"
                >
                  <option value="">Select District</option>
                  {districts.map((d) => (
                    <option key={d} value={d}>{d}</option>
                  ))}
                </select>
                <select
                  required
                  disabled={!relocForm.district || loadingMunis}
                  value={relocForm.new_municipality_id}
                  onChange={(e) => setRelocForm({ ...relocForm, new_municipality_id: e.target.value, new_ward_id: '' })}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white disabled:bg-slate-100"
                >
                  <option value="">
                    {!relocForm.district
                      ? 'Select district first'
                      : loadingMunis
                        ? 'Loading municipalities...'
                        : districtMunis.length === 0
                          ? `No municipalities configured for ${relocForm.district}`
                          : 'Select Municipality'}
                  </option>
                  {districtMunis.map((m) => (
                    <option key={m.id} value={m.id}>{m.name}</option>
                  ))}
                </select>
                <select
                  required
                  disabled={!relocForm.new_municipality_id || loadingWards}
                  value={relocForm.new_ward_id}
                  onChange={(e) => setRelocForm({ ...relocForm, new_ward_id: e.target.value })}
                  className="rounded-xl border border-slate-300 px-3 py-2 text-sm bg-white disabled:bg-slate-100"
                >
                  <option value="">
                    {!relocForm.new_municipality_id
                      ? 'Select municipality first'
                      : loadingWards
                        ? 'Loading wards...'
                        : muniWards.length === 0
                          ? 'No wards configured yet'
                          : 'Select Ward'}
                  </option>
                  {muniWards.map((w) => (
                    <option key={w.id} value={w.id}>{w.name}</option>
                  ))}
                </select>
              </div>
              {relocForm.new_municipality_id && !loadingWards && muniWards.length === 0 && (
                <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-800">
                  Official wards for <strong>{selectedNewMuni?.name || 'this municipality'}</strong> have not been configured yet. An authorized administrator must add wards before relocation requests can be submitted.
                </div>
              )}
              {relocForm.district && !loadingMunis && districtMunis.length === 0 && (
                <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-xs text-amber-800">
                  No urban municipalities are configured for <strong>{relocForm.district}</strong> district. An authorized administrator can add local civic bodies if applicable.
                </div>
              )}
              <input
                type="text"
                required
                value={relocForm.new_address}
                onChange={(e) => setRelocForm({ ...relocForm, new_address: e.target.value })}
                placeholder="New Residential Address"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <textarea
                rows={2}
                required
                minLength={10}
                value={relocForm.reason}
                onChange={(e) => setRelocForm({ ...relocForm, reason: e.target.value })}
                placeholder="Reason for permanent relocation (min 10 characters)"
                className="w-full rounded-xl border border-slate-300 px-3 py-2 text-sm"
              />
              <div className="flex justify-end">
                <button
                  type="submit"
                  disabled={submittingReloc}
                  className="inline-flex items-center gap-2 px-5 py-2 rounded-xl text-sm font-semibold text-white bg-navy hover:bg-navy-light disabled:opacity-60"
                >
                  {submittingReloc && <Loader2 className="w-4 h-4 animate-spin" />}
                  Submit Region Change Request
                </button>
              </div>
            </form>

            {changeRequests.length > 0 && (
              <div className="pt-3 border-t border-slate-100 space-y-2">
                <div className="text-xs font-semibold text-slate-500">Region Change History</div>
                {changeRequests.map((r) => (
                  <div key={r.id} className="rounded-xl border border-slate-200 p-3 text-xs flex items-center justify-between gap-2">
                    <div>
                      <span className="font-semibold text-navy">{r.old_municipality_name || 'Unassigned'}</span>
                      <span className="mx-1.5 text-slate-400">→</span>
                      <span className="font-semibold text-civic-teal">{r.new_municipality_name}</span>
                      <div className="text-slate-500">{r.new_address}</div>
                    </div>
                    <span className="px-2 py-0.5 rounded-full bg-slate-100 font-semibold uppercase text-[11px]">
                      {r.status}
                    </span>
                  </div>
                ))}
              </div>
            )}
          </div>
        )}
      </div>
    </DashboardLayout>
  );
}
