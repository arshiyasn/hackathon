import api, { clearAuthTokens, setAuthTokens } from './api';

export const authService = {
  async register(payload) {
    const { data } = await api.post('/auth/register', payload);
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  async login({ email, password, expected_role }) {
    const body = { email, password };
    if (expected_role) body.expected_role = expected_role;
    const { data } = await api.post('/auth/login', body);
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  async adminLogin({ email, password }) {
    const { data } = await api.post('/auth/admin-login', { email, password });
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  async officerLogin({ email, password }) {
    const { data } = await api.post('/auth/officer-login', { email, password });
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  async getGoogleConfig() {
    const { data } = await api.get('/auth/google/config');
    return data;
  },

  async googleLogin({ credential, expected_role }) {
    const body = { credential };
    if (expected_role) body.expected_role = expected_role;
    const { data } = await api.post('/auth/google', body);
    setAuthTokens(data.access_token, data.refresh_token);
    return data;
  },

  async getMe() {
    const { data } = await api.get('/auth/me');
    return data.user;
  },

  async updateProfile(payload) {
    const { data } = await api.put('/auth/me', payload);
    return data;
  },

  async changePassword({ current_password, new_password }) {
    const { data } = await api.post('/auth/change-password', { current_password, new_password });
    return data;
  },

  async forgotPassword(email) {
    const { data } = await api.post('/auth/forgot-password', { email });
    return data;
  },

  async resetPassword(token, new_password) {
    const { data } = await api.post('/auth/reset-password', { token, new_password });
    return data;
  },

  logout() {
    clearAuthTokens();
  },
};
