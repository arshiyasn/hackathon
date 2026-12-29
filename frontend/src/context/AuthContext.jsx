import { createContext, useCallback, useContext, useEffect, useState } from 'react';
import { getAccessToken } from '../services/api';
import { authService } from '../services/authService';

const AuthContext = createContext(null);

export function AuthProvider({ children }) {
  const [user, setUser] = useState(null);
  const [loading, setLoading] = useState(true);
  const [sessionExpiredMessage, setSessionExpiredMessage] = useState('');

  const restoreSession = useCallback(async () => {
    const token = getAccessToken();
    if (!token) {
      setUser(null);
      setLoading(false);
      return;
    }
    try {
      const profile = await authService.getMe();
      setUser(profile);
    } catch {
      authService.logout();
      setUser(null);
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    restoreSession();
  }, [restoreSession]);

  useEffect(() => {
    const handleExpired = () => {
      setUser(null);
      setSessionExpiredMessage('Your session expired. Please sign in again.');
    };
    window.addEventListener('civicfix:session-expired', handleExpired);
    return () => window.removeEventListener('civicfix:session-expired', handleExpired);
  }, []);

  const login = useCallback(async (credentials) => {
    setSessionExpiredMessage('');
    const data = await authService.login(credentials);
    setUser(data.user);
    return data;
  }, []);

  const loginWithGoogle = useCallback(async (payload) => {
    setSessionExpiredMessage('');
    const data = await authService.googleLogin(payload);
    setUser(data.user);
    return data;
  }, []);

  const register = useCallback(async (payload) => {
    setSessionExpiredMessage('');
    const data = await authService.register(payload);
    setUser(data.user);
    return data;
  }, []);

  const logout = useCallback(() => {
    authService.logout();
    setUser(null);
    setSessionExpiredMessage('');
  }, []);

  const refreshUser = useCallback(async () => {
    const profile = await authService.getMe();
    setUser(profile);
    return profile;
  }, []);

  const value = {
    user,
    loading,
    isAuthenticated: Boolean(user),
    sessionExpiredMessage,
    clearSessionExpiredMessage: () => setSessionExpiredMessage(''),
    login,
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
