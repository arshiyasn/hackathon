import { useCallback, useEffect, useRef, useState } from 'react';
import { Link, useNavigate } from 'react-router-dom';
import {
  Briefcase,
  Eye,
  EyeOff,
  Loader2,
  Lock,
  Mail,
  MapPin,
  Phone,
  ShieldCheck,
  User,
} from 'lucide-react';
import { useAuth } from '../../context/AuthContext';
import { useToast } from '../../context/ToastContext';
import { authService } from '../../services/authService';
import { regionService } from '../../services/regionService';
import { BrandLogo } from '../../components/common/BrandLogo';
import { ErrorBanner } from '../../components/common/States';
import { ANDHRA_PRADESH_DISTRICTS, ROLE_HOME_ROUTE } from '../../utils/constants';
import { extractErrorMessage } from '../../utils/formatters';

const LOGIN_ROLES = [
  {
    value: 'citizen',
    label: 'Citizen',
    buttonLabel: 'Sign In as Citizen',
    subtitle: 'Report & track',
    icon: User,
  },
  {
    value: 'officer',
    label: 'Staff / Officer',
    buttonLabel: 'Sign In as Staff',
    subtitle: 'Field resolution',
    icon: Briefcase,
  },
  {
    value: 'admin',
    label: 'Administrator',
    buttonLabel: 'Sign In as Administrator',
    subtitle: 'Manage system',
    icon: ShieldCheck,
  },
];

const EMPTY_LOGIN_FORM = { email: '', password: '' };
const EMPTY_REGISTER_FORM = {
  full_name: '',
  email: '',
  phone: '',
  password: '',
  district: '',
  municipality_id: '',
  ward_id: '',
  residential_address: '',
};
const GOOGLE_GSI_SRC = 'https://accounts.google.com/gsi/client';

function GoogleLogo({ className = 'w-5 h-5' }) {
  return (
    <svg className={className} viewBox="0 0 24 24" aria-hidden="true">
      <path
        fill="#4285F4"
        d="M23.745 12.27c0-.7-.06-1.4-.19-2.07H12v4.51h6.6c-.29 1.52-1.14 2.82-2.4 3.68v3.05h3.88c2.27-2.09 3.665-5.17 3.665-9.17z"
      />
      <path
        fill="#34A853"
        d="M12 24c3.24 0 5.95-1.08 7.93-2.91l-3.88-3.05c-1.08.72-2.45 1.16-4.05 1.16-3.12 0-5.77-2.11-6.72-4.96H1.29v3.14C3.26 21.3 7.31 24 12 24z"
      />
      <path
        fill="#FBBC05"
        d="M5.28 14.24c-.24-.72-.38-1.49-.38-2.24s.14-1.52.38-2.24V6.62H1.29C.47 8.24 0 10.06 0 12s.47 3.76 1.29 5.38l3.99-3.14z"
      />
      <path
        fill="#EA4335"
        d="M12 4.75c1.77 0 3.35.61 4.6 1.8l3.42-3.42C17.95 1.19 15.24 0 12 0 7.31 0 3.26 2.7 1.29 6.62l3.99 3.14c.95-2.85 3.6-4.96 6.72-4.96z"
      />
    </svg>
  );
}

function loadGoogleIdentityScript() {
  return new Promise((resolve, reject) => {
    if (window.google?.accounts?.id) {
      resolve(window.google);
      return;
    }
    const existing = document.querySelector(`script[src="${GOOGLE_GSI_SRC}"]`);
    if (existing) {
      existing.addEventListener('load', () => resolve(window.google));
      existing.addEventListener('error', () => reject(new Error('Failed to load Google Sign-In script.')));
      return;
    }
    const script = document.createElement('script');
    script.src = GOOGLE_GSI_SRC;
    script.async = true;
    script.defer = true;
    script.onload = () => resolve(window.google);
    script.onerror = () => reject(new Error('Failed to load Google Sign-In script.'));
    document.head.appendChild(script);
  });
}

export function AuthPage({ defaultTab = 'login' }) {
  const [tab, setTab] = useState(defaultTab);
  const [selectedRole, setSelectedRole] = useState('citizen');
  const [showPassword, setShowPassword] = useState(false);
  const [showForgot, setShowForgot] = useState(false);
  const [forgotEmail, setForgotEmail] = useState('');
  const [forgotResult, setForgotResult] = useState('');
  const [submitting, setSubmitting] = useState(false);
  const [googleBusy, setGoogleBusy] = useState(false);
  const [googleConfig, setGoogleConfig] = useState({ loaded: false, configured: false, clientId: '' });
  const [googleNotice, setGoogleNotice] = useState('');
  const [showGoogleFallbackBtn, setShowGoogleFallbackBtn] = useState(false);
  const [error, setError] = useState('');
  const [loginUnlocked, setLoginUnlocked] = useState(false);
  const [registerUnlocked, setRegisterUnlocked] = useState(false);

  const [loginForm, setLoginForm] = useState(EMPTY_LOGIN_FORM);
  const [registerForm, setRegisterForm] = useState(EMPTY_REGISTER_FORM);
  const [hierarchy, setHierarchy] = useState({
    districts: ANDHRA_PRADESH_DISTRICTS,
    municipalities: [],
  });
  const [districtMunis, setDistrictMunis] = useState([]);
  const [municipalityWards, setMunicipalityWards] = useState([]);
  const [loadingMunis, setLoadingMunis] = useState(false);
  const [loadingWards, setLoadingWards] = useState(false);
  const [regionApiError, setRegionApiError] = useState('');
  const [regionChoices, setRegionChoices] = useState(null);
  const [selectedRegionId, setSelectedRegionId] = useState('');
  const googleFallbackRef = useRef(null);
  const selectedRoleRef = useRef(selectedRole);

  useEffect(() => {
    let active = true;
    regionService
      .getHierarchy({ include_wards: 1 })
      .then((data) => {
        if (!active) return;
        const apiDistricts =
          Array.isArray(data?.districts) && data.districts.length === 26
            ? data.districts
            : ANDHRA_PRADESH_DISTRICTS;
        setHierarchy({
          districts: apiDistricts,
          municipalities: Array.isArray(data?.municipalities) ? data.municipalities : [],
        });
        setRegionApiError('');
      })
      .catch((err) => {
        if (!active) return;
        setHierarchy((prev) => ({ ...prev, districts: ANDHRA_PRADESH_DISTRICTS }));
        setRegionApiError(
          extractErrorMessage(
            err,
            'Could not load municipalities from the server. Ensure the latest Flask backend is running.'
          )
        );
      });
    return () => {
      active = false;
    };
  }, []);

  // Load municipalities strictly when a district is selected
  useEffect(() => {
    if (!registerForm.district) {
      setDistrictMunis([]);
      setMunicipalityWards([]);
      return;
    }
    let active = true;
    setLoadingMunis(true);
    regionService
      .getHierarchy({ district: registerForm.district, include_wards: 1 })
      .then((data) => {
        if (!active) return;
        setDistrictMunis(Array.isArray(data?.municipalities) ? data.municipalities : []);
        setRegionApiError('');
      })
      .catch(() => {
        if (!active) return;
        // Local fallback from already loaded AP hierarchy if API call fails transiently
        const local = hierarchy.municipalities.filter(
          (m) => (m.district || '').toLowerCase() === registerForm.district.toLowerCase()
        );
        setDistrictMunis(local);
      })
      .finally(() => {
        if (active) setLoadingMunis(false);
      });
    return () => {
      active = false;
    };
  }, [registerForm.district, hierarchy.municipalities]);

  // Load wards strictly when a municipality is selected
  useEffect(() => {
    if (!registerForm.municipality_id) {
      setMunicipalityWards([]);
      return;
    }
    let active = true;
    setLoadingWards(true);
    regionService
      .getMunicipalityWards(registerForm.municipality_id)
      .then((data) => {
        if (!active) return;
        setMunicipalityWards(Array.isArray(data?.wards) ? data.wards : []);
      })
      .catch(() => {
        if (!active) return;
        const found = districtMunis.find(
          (m) => String(m.id) === String(registerForm.municipality_id)
        );
        setMunicipalityWards(found?.wards || []);
      })
      .finally(() => {
        if (active) setLoadingWards(false);
      });
    return () => {
      active = false;
    };
  }, [registerForm.municipality_id, districtMunis]);

  const availableDistricts =
    hierarchy.districts?.length > 0 ? hierarchy.districts : ANDHRA_PRADESH_DISTRICTS;
  const availableMunis = districtMunis;
  const availableWards = municipalityWards;

  useEffect(() => {
    selectedRoleRef.current = selectedRole;
  }, [selectedRole]);

  useEffect(() => {
    setTab(defaultTab);
    setError('');
    setGoogleNotice('');
    setShowForgot(false);
    setShowPassword(false);
    setLoginUnlocked(false);
    setRegisterUnlocked(false);
    setLoginForm(EMPTY_LOGIN_FORM);
    setRegisterForm(EMPTY_REGISTER_FORM);
  }, [defaultTab]);

  useEffect(() => {
    let active = true;
    authService
      .getGoogleConfig()
      .then((res) => {
        if (!active) return;
        const envClientId = (import.meta.env.VITE_GOOGLE_CLIENT_ID || '').trim();
        const isEnvPlaceholder =
          !envClientId ||
          envClientId.startsWith('your-google-oauth-client-id') ||
          envClientId.startsWith('replace-with-');
        const resolvedId = res?.configured && res.client_id ? res.client_id : isEnvPlaceholder ? '' : envClientId;
        setGoogleConfig({
          loaded: true,
          configured: Boolean(res?.configured && resolvedId),
          clientId: resolvedId,
        });
      })
      .catch(() => {
        if (!active) return;
        setGoogleConfig({ loaded: true, configured: false, clientId: '' });
      });
    return () => {
      active = false;
    };
  }, []);

  const {
    login,
    adminLogin,
    officerLogin,
    setActiveRegion,
    loginWithGoogle,
    logout,
    register,
    sessionExpiredMessage,
    clearSessionExpiredMessage,
  } = useAuth();
  const toast = useToast();
  const navigate = useNavigate();

  const selectedRoleMeta = LOGIN_ROLES.find((r) => r.value === selectedRole) || LOGIN_ROLES[0];

  const handleGoogleCredential = useCallback(
    async (response) => {
      if (!response?.credential) {
        setError('Google Sign-In did not return a valid credential token.');
        setGoogleBusy(false);
        return;
      }
      setError('');
      setGoogleNotice('');
      setGoogleBusy(true);
      try {
        const expectedRole = selectedRoleRef.current;
        const data = await loginWithGoogle({
          credential: response.credential,
          expected_role: expectedRole,
        });

        if (data.user.role !== expectedRole) {
          logout();
          const actualLabel =
            LOGIN_ROLES.find((r) => r.value === data.user.role)?.label || data.user.role;
          setError(
            `Role mismatch: this account is registered as ${actualLabel}. Please select the ${actualLabel} login option.`
          );
          return;
        }

        toast.success(
          data.is_new_user
            ? `Account created! Welcome, ${data.user.full_name}!`
            : `Welcome back, ${data.user.full_name}!`
        );
        const redirectTo = ROLE_HOME_ROUTE[data.user.role] || '/dashboard';
        navigate(redirectTo, { replace: true });
      } catch (err) {
        setError(extractErrorMessage(err, 'Google Sign-In failed.'));
      } finally {
        setGoogleBusy(false);
      }
    },
    [loginWithGoogle, logout, navigate, toast]
  );

  const handleGoogleButtonClick = async () => {
    setError('');
    setGoogleNotice('');

    if (!googleConfig.configured || !googleConfig.clientId) {
      setGoogleNotice(
        'Google Sign-In is not configured yet. Please set GOOGLE_CLIENT_ID in backend/.env (and VITE_GOOGLE_CLIENT_ID in frontend/.env) to enable real Google OAuth.'
      );
      return;
    }

    setGoogleBusy(true);
    try {
      const google = await loadGoogleIdentityScript();
      google.accounts.id.initialize({
        client_id: googleConfig.clientId,
        callback: handleGoogleCredential,
        cancel_on_tap_outside: true,
      });

      google.accounts.id.prompt((notification) => {
        if (
          notification.isNotDisplayed?.() ||
          notification.isSkippedMoment?.() ||
          notification.isDismissedMoment?.()
        ) {
          setShowGoogleFallbackBtn(true);
          setGoogleBusy(false);
          if (googleFallbackRef.current) {
            googleFallbackRef.current.innerHTML = '';
            google.accounts.id.renderButton(googleFallbackRef.current, {
              theme: 'outline',
              size: 'large',
              text: 'continue_with',
              width: 320,
            });
          }
        }
      });
    } catch (err) {
      setGoogleBusy(false);
      setError(err.message || 'Unable to start Google Sign-In.');
    }
  };

  const switchTab = (nextTab) => {
    setTab(nextTab);
    setError('');
    setGoogleNotice('');
    setShowForgot(false);
    setShowPassword(false);
    setShowGoogleFallbackBtn(false);
    setLoginUnlocked(false);
    setRegisterUnlocked(false);
    if (nextTab === 'register') {
      setRegisterForm(EMPTY_REGISTER_FORM);
    } else {
      setLoginForm(EMPTY_LOGIN_FORM);
    }
  };

  const handleLogin = async (e) => {
    e.preventDefault();
    setError('');
    setGoogleNotice('');
    if (!loginForm.email.trim() || !loginForm.password) {
      setError('Please enter both your email address and password.');
      return;
    }
    setSubmitting(true);
    try {
      if (selectedRole === 'admin') {
        const data = await adminLogin({
          email: loginForm.email.trim(),
          password: loginForm.password,
        });
        if (data.user.must_change_password) {
          toast.info('Security requirement: please change your initial password now.');
          navigate('/profile', { replace: true });
          return;
        }
        if (data.user.role === 'super_admin') {
          toast.success(`Welcome back, ${data.user.full_name}!`);
          navigate('/super-admin', { replace: true });
          return;
        }
        const regions = data.authorized_regions || data.user.authorized_regions || [];
        if (regions.length === 0) {
          logout();
          setError('No authorized regions are assigned to this administrator account.');
          return;
        }
        if (regions.length === 1) {
          setActiveRegion(regions[0].municipality_id || regions[0].id);
          toast.success(`Welcome back, ${data.user.full_name}!`);
          navigate('/admin', { replace: true });
          return;
        }
        setRegionChoices(regions);
        setSelectedRegionId(String(regions[0].municipality_id || regions[0].id));
        return;
      }

      if (selectedRole === 'officer') {
        const data = await officerLogin({
          email: loginForm.email.trim(),
          password: loginForm.password,
        });
        if (data.user.must_change_password) {
          toast.info('Security requirement: please change your temporary password now.');
          navigate('/profile', { replace: true });
          return;
        }
        toast.success(`Welcome back, ${data.user.full_name}!`);
        navigate('/officer', { replace: true });
        return;
      }

      const data = await login({
        email: loginForm.email.trim(),
        password: loginForm.password,
        expected_role: selectedRole,
      });

      if (data.user.role !== selectedRole) {
        logout();
        const actualLabel =
          LOGIN_ROLES.find((r) => r.value === data.user.role)?.label || data.user.role;
        setError(
          `Role mismatch: this account is registered as ${actualLabel}. Please select the ${actualLabel} login option.`
        );
        return;
      }

      toast.success(`Welcome back, ${data.user.full_name}!`);
      const redirectTo = ROLE_HOME_ROUTE[data.user.role] || '/dashboard';
      navigate(redirectTo, { replace: true });
    } catch (err) {
      if (err?.response?.status === 404) {
        setError(
          'Login API endpoint returned 404 (not found). Please restart the Flask backend server from D:\\yukthi\\backend so the latest routes are loaded.'
        );
      } else {
        setError(extractErrorMessage(err, 'Invalid email or password.'));
      }
    } finally {
      setSubmitting(false);
    }
  };

  const handleRegister = async (e) => {
    e.preventDefault();
    setError('');
    if (registerForm.full_name.trim().length < 2) {
      setError('Full name must be at least 2 characters.');
      return;
    }
    if (registerForm.password.length < 6) {
      setError('Password must be at least 6 characters.');
      return;
    }
    if (!registerForm.district) {
      setError('Please select your Andhra Pradesh district.');
      return;
    }
    if (!registerForm.municipality_id) {
      setError('Please select your Municipality / Municipal Corporation.');
      return;
    }
    if (registerForm.residential_address.trim().length < 5) {
      setError('Please enter your residential address.');
      return;
    }
    setSubmitting(true);
    try {
      const selectedWard = availableWards.find((w) => String(w.id) === String(registerForm.ward_id));
      const payload = {
        full_name: registerForm.full_name.trim(),
        email: registerForm.email.trim(),
        phone: registerForm.phone.trim() || null,
        password: registerForm.password,
        district: registerForm.district,
        municipality_id: Number(registerForm.municipality_id),
        ward_id: registerForm.ward_id ? Number(registerForm.ward_id) : null,
        ward_name: selectedWard?.name || null,
        residential_address: registerForm.residential_address.trim(),
      };
      const data = await register(payload);
      toast.success('Account created and Andhra Pradesh jurisdiction verified!');
      navigate(ROLE_HOME_ROUTE[data.user.role] || '/dashboard', { replace: true });
    } catch (err) {
      setError(extractErrorMessage(err, 'Unable to create your account.'));
    } finally {
      setSubmitting(false);
    }
  };

  return (
    <div className="min-h-screen bg-civic-bg flex items-center justify-center p-4 sm:p-6">
      <div className="max-w-4xl w-full bg-white rounded-3xl shadow-elevated overflow-hidden border border-civic-border grid grid-cols-1 md:grid-cols-12">
        {/* Left Navy Branding Panel with portrait gandikota.jpg preserved */}
        <div className="md:col-span-5 bg-navy text-white p-8 flex flex-col justify-between gap-6">
          <div>
            <Link to="/">
              <BrandLogo dark />
            </Link>
            <h2 className="font-heading text-2xl font-bold mt-6 leading-snug">
              Building a Smarter, Cleaner Andhra Pradesh Together
            </h2>
            <p className="text-sm text-slate-300 mt-2 leading-relaxed">
              Sign in with JWT-secured authentication to report civic grievances, track status updates,
              or manage municipal departments.
            </p>
          </div>

          <div className="rounded-2xl overflow-hidden border border-white/15 bg-navy-light p-2 max-w-[210px] mx-auto w-full">
            <div className="rounded-xl overflow-hidden aspect-[2/3] bg-slate-900">
              <img
                src="/images/gandikota.jpg"
                alt="Gandikota gorge in Andhra Pradesh"
                className="w-full h-full object-contain"
              />
            </div>
            <div className="text-[11px] text-slate-300 text-center pt-2">
              Andhra Pradesh · Civic Heritage
            </div>
          </div>
        </div>

        {/* Right Form Panel */}
        <div className="md:col-span-7 p-6 sm:p-10 flex flex-col justify-center">
          {/* Tabs */}
          <div className="flex border-b border-slate-200 mb-6">
            <button
              type="button"
              onClick={() => switchTab('login')}
              className={`flex-1 pb-3 text-sm font-heading font-semibold border-b-2 transition-colors ${
                tab === 'login'
                  ? 'border-civic-teal text-navy'
                  : 'border-transparent text-slate-400 hover:text-slate-600'
              }`}
            >
              Login
            </button>
            <button
              type="button"
              onClick={() => switchTab('register')}
              className={`flex-1 pb-3 text-sm font-heading font-semibold border-b-2 transition-colors ${
                tab === 'register'
                  ? 'border-civic-teal text-navy'
                  : 'border-transparent text-slate-400 hover:text-slate-600'
              }`}
            >
              Register
            </button>
          </div>

          {sessionExpiredMessage && (
            <div className="mb-4 rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-sm text-amber-800 flex items-center justify-between gap-2">
              <span>{sessionExpiredMessage}</span>
              <button
                type="button"
                onClick={clearSessionExpiredMessage}
                className="text-xs font-semibold underline"
              >
                Dismiss
              </button>
            </div>
          )}

          {error && (
            <div className="mb-4">
              <ErrorBanner message={error} />
            </div>
          )}

          {googleNotice && (
            <div
              role="status"
              className="mb-4 rounded-xl bg-amber-50 border border-amber-200 px-4 py-3 text-xs text-amber-900"
            >
              {googleNotice}
            </div>
          )}

          {tab === 'login' ? (
            regionChoices ? (
              <div className="space-y-4">
                <h3 className="font-heading text-lg font-bold text-navy">Select Authorized Region</h3>
                <p className="text-xs text-slate-600">
                  Choose one of your assigned municipalities to open the administrator dashboard.
                </p>
                <div className="space-y-2">
                  {regionChoices.map((r) => {
                    const rid = String(r.municipality_id || r.id);
                    const active = selectedRegionId === rid;
                    return (
                      <button
                        key={rid}
                        type="button"
                        onClick={() => setSelectedRegionId(rid)}
                        className={`w-full text-left px-4 py-3 rounded-xl border text-xs flex items-center gap-2.5 ${
                          active ? 'bg-teal-50 border-civic-teal text-navy ring-2 ring-civic-teal/20' : 'border-slate-200 hover:border-slate-300'
                        }`}
                      >
                        <MapPin className="w-4 h-4 text-civic-teal shrink-0" />
                        <div>
                          <div className="font-heading font-semibold text-sm">{r.name}</div>
                          <div className="text-slate-500">{[r.city, r.district, r.state].filter(Boolean).join(', ')}</div>
                        </div>
                      </button>
                    );
                  })}
                </div>
                <button
                  type="button"
                  onClick={() => {
                    setActiveRegion(selectedRegionId);
                    navigate('/admin', { replace: true });
                  }}
                  className="w-full py-3 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark"
                >
                  Open Region Dashboard
                </button>
                <button
                  type="button"
                  onClick={() => {
                    logout();
                    setRegionChoices(null);
                  }}
                  className="w-full text-xs font-semibold text-slate-500 hover:text-navy"
                >
                  Cancel & Sign Out
                </button>
              </div>
            ) : showForgot ? (
              <form
                key="forgot-form"
                onSubmit={async (e) => {
                  e.preventDefault();
                  setError('');
                  setForgotResult('');
                  setSubmitting(true);
                  try {
                    const res = await authService.forgotPassword(forgotEmail.trim());
                    setForgotResult(res.message);
                  } catch (err) {
                    setError(extractErrorMessage(err, 'Unable to process password reset request.'));
                  } finally {
                    setSubmitting(false);
                  }
                }}
                className="space-y-4"
              >
                <h3 className="font-heading text-lg font-bold text-navy">Forgot Password</h3>
                <p className="text-xs text-slate-600">
                  Enter your registered email address to request a password reset.
                </p>
                {forgotResult && (
                  <div className="rounded-xl bg-teal-50 border border-teal-200 px-4 py-3 text-xs text-teal-900">
                    {forgotResult}
                  </div>
                )}
                <div>
                  <label htmlFor="forgot-email" className="block text-sm font-medium text-navy mb-1">
                    Email Address
                  </label>
                  <input
                    id="forgot-email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    required
                    value={forgotEmail}
                    onChange={(e) => setForgotEmail(e.target.value)}
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-slate-300 px-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                </div>
                <button
                  type="submit"
                  disabled={submitting}
                  className="w-full py-3 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark disabled:opacity-60"
                >
                  {submitting ? 'Submitting...' : 'Request Password Reset'}
                </button>
                <button
                  type="button"
                  onClick={() => {
                    setShowForgot(false);
                    setError('');
                    setForgotResult('');
                  }}
                  className="w-full text-center text-xs font-semibold text-civic-teal hover:underline"
                >
                  ← Back to Login
                </button>
              </form>
            ) : (
              <div key="login-panel" className="space-y-4">
                <form key="login-form" onSubmit={handleLogin} autoComplete="off" className="space-y-4">
                  <div>
                    <label className="block text-xs font-semibold uppercase tracking-wide text-slate-500 mb-2">
                      Select Account Type
                    </label>
                    <div
                      className="grid grid-cols-1 sm:grid-cols-3 gap-2.5"
                      role="radiogroup"
                      aria-label="Login role selection"
                    >
                      {LOGIN_ROLES.map((roleOption) => {
                        const Icon = roleOption.icon;
                        const active = selectedRole === roleOption.value;
                        return (
                          <button
                            key={roleOption.value}
                            type="button"
                            role="radio"
                            aria-checked={active}
                            onClick={() => {
                              setSelectedRole(roleOption.value);
                              setLoginForm(EMPTY_LOGIN_FORM);
                              setLoginUnlocked(false);
                              setShowPassword(false);
                              setShowGoogleFallbackBtn(false);
                              setGoogleNotice('');
                              setError('');
                            }}
                            className={`flex flex-col items-center text-center gap-1 px-3 py-3 rounded-xl border text-xs transition-all ${
                              active
                                ? 'bg-teal-50 border-civic-teal text-navy ring-2 ring-civic-teal/20 shadow-sm'
                                : 'bg-slate-50/70 border-slate-200 text-slate-600 hover:border-slate-300 hover:bg-white'
                            }`}
                          >
                            <div
                              className={`w-8 h-8 rounded-lg flex items-center justify-center ${
                                active
                                  ? 'bg-civic-teal text-white'
                                  : 'bg-white border border-slate-200 text-slate-500'
                              }`}
                            >
                              <Icon className="w-4 h-4" />
                            </div>
                            <span className="font-heading font-semibold text-xs leading-tight">
                              {roleOption.label}
                            </span>
                            <span className="text-[10px] text-slate-500 leading-tight">
                              {roleOption.subtitle}
                            </span>
                          </button>
                        );
                      })}
                    </div>
                  </div>

                  <div>
                    <label htmlFor="login-email" className="block text-sm font-medium text-navy mb-1">
                      Email Address
                    </label>
                    <div className="relative">
                      <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        id="login-email"
                        name="civicfix_login_email"
                        type="email"
                        autoComplete="off"
                        readOnly={!loginUnlocked}
                        onFocus={() => setLoginUnlocked(true)}
                        onMouseDown={() => setLoginUnlocked(true)}
                        onTouchStart={() => setLoginUnlocked(true)}
                        required
                        value={loginForm.email}
                        onChange={(e) => setLoginForm({ ...loginForm, email: e.target.value })}
                        placeholder="you@example.com"
                        className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                      />
                    </div>
                  </div>

                  <div>
                    <label htmlFor="login-password" className="block text-sm font-medium text-navy mb-1">
                      Password
                    </label>
                    <div className="relative">
                      <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                      <input
                        id="login-password"
                        name="civicfix_login_password"
                        type={showPassword ? 'text' : 'password'}
                        autoComplete="new-password"
                        readOnly={!loginUnlocked}
                        onFocus={() => setLoginUnlocked(true)}
                        onMouseDown={() => setLoginUnlocked(true)}
                        onTouchStart={() => setLoginUnlocked(true)}
                        required
                        value={loginForm.password}
                        onChange={(e) => setLoginForm({ ...loginForm, password: e.target.value })}
                        placeholder="Enter your password"
                        className="w-full rounded-xl border border-slate-300 pl-10 pr-11 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                      />
                      <button
                        type="button"
                        onClick={() => setShowPassword((prev) => !prev)}
                        className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-navy"
                        aria-label={showPassword ? 'Hide password' : 'Show password'}
                      >
                        {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                      </button>
                    </div>
                  </div>

                  <div className="flex justify-end -mt-2">
                    <button
                      type="button"
                      onClick={() => {
                        setShowForgot(true);
                        setError('');
                        setGoogleNotice('');
                        setForgotEmail(loginForm.email);
                      }}
                      className="text-xs font-medium text-civic-teal hover:underline"
                    >
                      Forgot Password?
                    </button>
                  </div>

                  <button
                    type="submit"
                    disabled={submitting || googleBusy}
                    className="w-full py-3 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark transition-colors flex items-center justify-center gap-2 disabled:opacity-60"
                  >
                    {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                    {submitting ? 'Signing in...' : selectedRoleMeta.buttonLabel}
                  </button>
                </form>

                {/* OR Divider + Continue with Google */}
                <div className="relative flex items-center py-1">
                  <div className="flex-grow border-t border-slate-200" />
                  <span className="shrink-0 mx-3 text-xs font-semibold uppercase tracking-wider text-slate-400">
                    OR
                  </span>
                  <div className="flex-grow border-t border-slate-200" />
                </div>

                <button
                  type="button"
                  onClick={handleGoogleButtonClick}
                  disabled={submitting || googleBusy}
                  className="w-full py-2.5 px-4 rounded-xl border border-slate-300 bg-white hover:bg-slate-50 text-navy font-semibold text-sm transition-colors flex items-center justify-center gap-3 disabled:opacity-60 shadow-sm"
                >
                  {googleBusy ? (
                    <Loader2 className="w-4 h-4 animate-spin text-civic-teal" />
                  ) : (
                    <GoogleLogo className="w-5 h-5" />
                  )}
                  <span>{googleBusy ? 'Connecting to Google...' : 'Continue with Google'}</span>
                </button>

                {showGoogleFallbackBtn && (
                  <div className="flex justify-center pt-1">
                    <div ref={googleFallbackRef} />
                  </div>
                )}

                {selectedRole === 'citizen' ? (
                  <p className="text-center text-xs text-slate-500 pt-1">
                    New citizen?{' '}
                    <button
                      type="button"
                      onClick={() => switchTab('register')}
                      className="text-civic-teal font-semibold hover:underline"
                    >
                      Create an account
                    </button>
                  </p>
                ) : (
                  <p className="text-center text-xs text-slate-500 pt-1">
                    Staff and administrator accounts are provisioned by the municipality.
                  </p>
                )}

                <div className="mt-2 pt-4 border-t border-slate-100 text-center">
                  <Link to="/" className="text-xs text-slate-500 hover:text-navy">
                    ← Back to Home
                  </Link>
                </div>
              </div>
            )
          ) : (
            <form key="register-form" onSubmit={handleRegister} autoComplete="off" className="space-y-4">
              <div>
                <label htmlFor="register-full-name" className="block text-sm font-medium text-navy mb-1">
                  Full Name
                </label>
                <div className="relative">
                  <User className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="register-full-name"
                    name="full_name"
                    type="text"
                    autoComplete="name"
                    readOnly={!registerUnlocked}
                    onFocus={() => setRegisterUnlocked(true)}
                    onMouseDown={() => setRegisterUnlocked(true)}
                    onTouchStart={() => setRegisterUnlocked(true)}
                    required
                    value={registerForm.full_name}
                    onChange={(e) => setRegisterForm({ ...registerForm, full_name: e.target.value })}
                    placeholder="Your full name"
                    className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="register-email" className="block text-sm font-medium text-navy mb-1">
                  Email Address
                </label>
                <div className="relative">
                  <Mail className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="register-email"
                    name="email"
                    type="email"
                    autoComplete="email"
                    readOnly={!registerUnlocked}
                    onFocus={() => setRegisterUnlocked(true)}
                    onMouseDown={() => setRegisterUnlocked(true)}
                    onTouchStart={() => setRegisterUnlocked(true)}
                    required
                    value={registerForm.email}
                    onChange={(e) => setRegisterForm({ ...registerForm, email: e.target.value })}
                    placeholder="you@example.com"
                    className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="register-phone" className="block text-sm font-medium text-navy mb-1">
                  Phone Number (Optional)
                </label>
                <div className="relative">
                  <Phone className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="register-phone"
                    name="phone"
                    type="tel"
                    autoComplete="tel"
                    readOnly={!registerUnlocked}
                    onFocus={() => setRegisterUnlocked(true)}
                    onMouseDown={() => setRegisterUnlocked(true)}
                    onTouchStart={() => setRegisterUnlocked(true)}
                    value={registerForm.phone}
                    onChange={(e) => setRegisterForm({ ...registerForm, phone: e.target.value })}
                    placeholder="+91 98480 00000"
                    className="w-full rounded-xl border border-slate-300 pl-10 pr-4 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                </div>
              </div>

              <div>
                <label htmlFor="register-password" className="block text-sm font-medium text-navy mb-1">
                  Password
                </label>
                <div className="relative">
                  <Lock className="w-4 h-4 text-slate-400 absolute left-3.5 top-1/2 -translate-y-1/2" />
                  <input
                    id="register-password"
                    name="new_password"
                    type={showPassword ? 'text' : 'password'}
                    autoComplete="new-password"
                    readOnly={!registerUnlocked}
                    onFocus={() => setRegisterUnlocked(true)}
                    onMouseDown={() => setRegisterUnlocked(true)}
                    onTouchStart={() => setRegisterUnlocked(true)}
                    required
                    minLength={6}
                    value={registerForm.password}
                    onChange={(e) => setRegisterForm({ ...registerForm, password: e.target.value })}
                    placeholder="Minimum 6 characters"
                    className="w-full rounded-xl border border-slate-300 pl-10 pr-11 py-2.5 text-sm focus:outline-none focus:ring-2 focus:ring-civic-teal"
                  />
                  <button
                    type="button"
                    onClick={() => setShowPassword((prev) => !prev)}
                    className="absolute right-3 top-1/2 -translate-y-1/2 text-slate-400 hover:text-navy"
                    aria-label={showPassword ? 'Hide password' : 'Show password'}
                  >
                    {showPassword ? <EyeOff className="w-4 h-4" /> : <Eye className="w-4 h-4" />}
                  </button>
                </div>
              </div>

              {/* Andhra Pradesh District / Municipality / Ward Selection (no Country, State, Postal Code, or extra location button) */}
              <div className="rounded-xl bg-slate-50 border border-slate-200 p-3.5 space-y-2.5">
                <div className="text-xs font-semibold text-navy flex items-center gap-1.5">
                  <MapPin className="w-3.5 h-3.5 text-civic-teal" />
                  Registered Jurisdiction (Andhra Pradesh)
                </div>

                {regionApiError && (
                  <div className="rounded-lg bg-amber-50 border border-amber-200 px-3 py-2 text-[11px] text-amber-800">
                    {regionApiError}
                  </div>
                )}

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">District *</label>
                    <select
                      required
                      value={registerForm.district}
                      onChange={(e) =>
                        setRegisterForm({
                          ...registerForm,
                          district: e.target.value,
                          municipality_id: '',
                          ward_id: '',
                        })
                      }
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
                    >
                      <option value="">Select District</option>
                      {availableDistricts.map((d) => (
                        <option key={d} value={d}>{d}</option>
                      ))}
                    </select>
                  </div>

                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">Municipality / Municipal Corporation *</label>
                    <select
                      required
                      disabled={!registerForm.district || loadingMunis}
                      value={registerForm.municipality_id}
                      onChange={(e) =>
                        setRegisterForm({
                          ...registerForm,
                          municipality_id: e.target.value,
                          ward_id: '',
                        })
                      }
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white disabled:bg-slate-100"
                    >
                      <option value="">
                        {!registerForm.district
                          ? 'Select a district first'
                          : loadingMunis
                            ? 'Loading municipalities...'
                            : availableMunis.length === 0
                              ? `No municipalities configured for ${registerForm.district}`
                              : 'Select Municipality'}
                      </option>
                      {availableMunis.map((m) => (
                        <option key={m.id} value={m.id}>{m.name}</option>
                      ))}
                    </select>
                  </div>
                </div>

                <div className="grid grid-cols-1 sm:grid-cols-2 gap-2.5">
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">Ward Number / Name</label>
                    <select
                      disabled={!registerForm.municipality_id || loadingWards}
                      value={registerForm.ward_id}
                      onChange={(e) => setRegisterForm({ ...registerForm, ward_id: e.target.value })}
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white disabled:bg-slate-100"
                    >
                      <option value="">
                        {!registerForm.municipality_id
                          ? 'Select a municipality first'
                          : loadingWards
                            ? 'Loading wards...'
                            : availableWards.length === 0
                              ? 'No wards configured for this municipality'
                              : 'Select Ward'}
                      </option>
                      {availableWards.map((w) => (
                        <option key={w.id} value={w.id}>{w.name}</option>
                      ))}
                    </select>
                  </div>
                  <div>
                    <label className="block text-[11px] font-medium text-slate-600 mb-1">Residential Address *</label>
                    <input
                      type="text"
                      required
                      value={registerForm.residential_address}
                      onChange={(e) => setRegisterForm({ ...registerForm, residential_address: e.target.value })}
                      placeholder="House No, Street, Locality"
                      className="w-full rounded-lg border border-slate-300 px-2.5 py-2 text-xs bg-white"
                    />
                  </div>
                </div>
              </div>

              <button
                type="submit"
                disabled={submitting}
                className="w-full py-3 rounded-xl font-semibold text-sm text-white bg-civic-teal hover:bg-civic-teal-dark transition-colors flex items-center justify-center gap-2 disabled:opacity-60"
              >
                {submitting && <Loader2 className="w-4 h-4 animate-spin" />}
                {submitting ? 'Creating Account...' : 'Create Citizen Account'}
              </button>

              <p className="text-center text-xs text-slate-500 pt-2">
                Already registered?{' '}
                <button
                  type="button"
                  onClick={() => switchTab('login')}
                  className="text-civic-teal font-semibold hover:underline"
                >
                  Sign in here
                </button>
              </p>
            </form>
          )}
        </div>
      </div>
    </div>
  );
}
