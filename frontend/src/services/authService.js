import api, { clearAuthTokens, setAuthTokens } from './api';

export const authService = {
  async register({ full_name, email, password, phone }) {
    const { data } = await api.post('/auth/register', {
      full_name,
      email,
      password,
      phone: phone || null,
    });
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

  async updateProfile({ full_name, phone }) {
    const { data } = await api.put('/auth/me', {
      full_name,
      phone: phone || null,
    });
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
