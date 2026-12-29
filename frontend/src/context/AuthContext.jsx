import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { getAccessToken, getActiveRegionId, setActiveRegionId } from '../services/api';
import { authService } from '../services/authService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [authorizedRegions, setAuthorizedRegions] = useState([]);
  const [activeRegionId, setActiveRegionState] = useState(getActiveRegionId() || '');
  const [loading, setLoading] = useState(true);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const syncRegionsFromUser = useCallback((profile, explicitRegions = null) => {
    const regions = explicitRegions || profile?.authorized_regions || [];
    setAuthorizedRegions(regions);
    if (profile?.role === 'admin') {
      const current = getActiveRegionId();
      const validIds = regions.map((r) => String(r.municipality_id || r.id));
      if (current && validIds.includes(current)) {
        setActiveRegionState(current);
      } else if (validIds.length > 0) {
        const nextId = validIds[0];
        setActiveRegionId(nextId);
        setActiveRegionState(nextId);
      }
    } else if (profile?.role === 'super_admin') {
      const current = getActiveRegionId();
      setActiveRegionState(current || '');
    } else {
      setActiveRegionId(null);
      setActiveRegionState('');
    }
  }, []);

  const setActiveRegion = useCallback((regionId) => {
    const next = regionId ? String(regionId) : '';
    setActiveRegionId(next || null);
    setActiveRegionState(next);
  }, []);

  const restoreSession = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setAuthorizedRegions([]);
      setLoading(false);
      return;
    }
    try {
      const profile = await authService.getMe();
      setUser(profile);
      syncRegionsFromUser(profile);
    } catch {
      authService.logout();
      setUser(null);
      setAuthorizedRegions([]);
    } finally {
      setLoading(false);
    }
  }, [syncRegionsFromUser]);

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
      setAuthorizedRegions([]);
      setActiveRegionState('');
      setSessionExpiredMessage('Your session expired. Please sign in again.');
    };
    window.addEventListener('civicfix:session-expired', handleExpired);
    return () => window.removeEventListener('civicfix:session-expired', handleExpired);
  }, []);

  const login = useCallback(
    async (credentials) => {
      setSessionExpiredMessage('');
      const data = await authService.login(credentials);
      setUser(data.user);
      syncRegionsFromUser(data.user, data.authorized_regions);
      return data;
    },
    [syncRegionsFromUser]
  );

  const adminLogin = useCallback(
    async (credentials) => {
      setSessionExpiredMessage('');
      const data = await authService.adminLogin(credentials);
      setUser(data.user);
      syncRegionsFromUser(data.user, data.authorized_regions);
      return data;
    },
    [syncRegionsFromUser]
  );

  const officerLogin = useCallback(
    async (credentials) => {
      setSessionExpiredMessage('');
      const data = await authService.officerLogin(credentials);
      setUser(data.user);
      syncRegionsFromUser(data.user);
      return data;
    },
    [syncRegionsFromUser]
  );

  const loginWithGoogle = useCallback(
    async (payload) => {
      setSessionExpiredMessage('');
      const data = await authService.googleLogin(payload);
      setUser(data.user);
      syncRegionsFromUser(data.user);
      return data;
    },
    [syncRegionsFromUser]
  );

  const register = useCallback(
    async (payload) => {
      setSessionExpiredMessage('');
      const data = await authService.register(payload);
      setUser(data.user);
      syncRegionsFromUser(data.user);
      return data;
    },
    [syncRegionsFromUser]
  );

  const logout = useCallback(() => {
    authService.logout();
    setUser(null);
    setAuthorizedRegions([]);
    setActiveRegionState('');
    setSessionExpiredMessage('');
  }, []);

  const refreshUser = useCallback(async () => {
    const profile = await authService.getMe();
    setUser(profile);
    syncRegionsFromUser(profile);
    return profile;
  }, [syncRegionsFromUser]);

  const activeRegion =
    authorizedRegions.find((r) => String(r.municipality_id || r.id) === String(activeRegionId)) ||
    null;

  const value = {
    user,
    loading,
    isAuthenticated: Boolean(user),
    isSuperAdmin: user?.role === 'super_admin',
    isAdmin: user?.role === 'admin' || user?.role === 'super_admin',
    isOfficer: user?.role === 'officer',
    authorizedRegions,
    activeRegionId,
    activeRegion,
    setActiveRegion,
    sessionExpiredMessage,
    clearSessionExpiredMessage: () => setSessionExpiredMessage(''),
    login,
    adminLogin,
    officerLogin,
    loginWithGoogle,
    register,
    logout,
    refreshUser,
    setUser,
  };

  return <AuthContext.Provider value={value}>{children}</AuthContext.Provider>;
}

export function useAuth() {
  const ctx = useContext(AuthContext);
  if (!ctx) throw new Error('useAuth must be used inside AuthProvider');
  return ctx;
}
