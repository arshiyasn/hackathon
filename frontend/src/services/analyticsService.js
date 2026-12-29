import api from './api';

export const analyticsService = {
  async getPublicStats() {
    const { data } = await api.get('/public/stats');
    return data;
  },

  async getCitizenDashboard() {
    const { data } = await api.get('/dashboard/citizen');
    return data;
  },

  async getAdminDashboard(params = {}) {
    const { data } = await api.get('/admin/dashboard', { params });
    return data;
  },

  async getHealth() {
    const { data } = await api.get('/health');
    return data;
  },
};
