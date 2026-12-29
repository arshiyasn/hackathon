import api from './api';

export const platformService = {
  async getPublicCategories() {
    const { data } = await api.get('/categories');
    return data.categories || [];
  },

  async reverseGeocode(lat, lng) {
    const { data } = await api.get('/geocode/reverse', { params: { lat, lng } });
    return data;
  },

  // Notifications
  async getNotifications() {
    const { data } = await api.get('/notifications');
    return data;
  },
  async markNotificationRead(id) {
    const { data } = await api.patch(`/notifications/${id}/read`);
    return data;
  },
  async markAllNotificationsRead() {
    const { data } = await api.patch('/notifications/read-all');
    return data;
  },

  // Admin: Smart Officer Recommendations
  async getRecommendedOfficers(identifier) {
    const { data } = await api.get(
      `/admin/complaints/${encodeURIComponent(identifier)}/recommended-officers`
    );
    return data;
  },

  // Admin: Citizens Management
  async listCitizens(search = '') {
    const { data } = await api.get('/admin/citizens', {
      params: search ? { search } : {},
    });
    return data;
  },
  async setCitizenStatus(citizenId, isActive) {
    const { data } = await api.patch(`/admin/citizens/${citizenId}/status`, {
      is_active: Boolean(isActive),
    });
    return data;
  },

  // Admin: Categories Management
  async listAllCategories() {
    const { data } = await api.get('/admin/categories');
    return data.categories || [];
  },
  async createCategory(payload) {
    const { data } = await api.post('/admin/categories', payload);
    return data;
  },
  async updateCategory(id, payload) {
    const { data } = await api.put(`/admin/categories/${id}`, payload);
    return data;
  },

  // Admin: Storage Monitoring & Cleanup
  async getStorageStats() {
    const { data } = await api.get('/admin/storage');
    return data;
  },
  async cleanupOrphanedFiles() {
    const { data } = await api.post('/admin/storage/cleanup');
    return data;
  },

  // Admin: Platform Settings
  async getSettings() {
    const { data } = await api.get('/admin/settings');
    return data.settings || [];
  },
  async updateSettings(settingsMap) {
    const { data } = await api.put('/admin/settings', { settings: settingsMap });
    return data;
  },

  // AI Assistant & Pre-Submit Duplicate Check
  async aiAssist(payload) {
    const { data } = await api.post('/ai/assist', payload);
    return data;
  },
  async checkPreSubmitDuplicates(payload) {
    const { data } = await api.post('/ai/check-duplicates', payload);
    return data;
  },

  // Analytics: Hotspots, Duplicates, SLA Escalations, Audit Logs, Performance, Reports
  async getHotspots(days = 90) {
    const { data } = await api.get('/admin/analytics/hotspots', { params: { days } });
    return data;
  },
  async getDuplicates() {
    const { data } = await api.get('/admin/duplicates');
    return data;
  },
  async getEscalations() {
    const { data } = await api.get('/admin/escalations');
    return data;
  },
  async checkSlaEscalations() {
    const { data } = await api.post('/admin/sla/check-escalations');
    return data;
  },
  async getAuditLogs() {
    const { data } = await api.get('/admin/audit-logs');
    return data;
  },
  async getOfficerPerformance() {
    const { data } = await api.get('/admin/officers/performance');
    return data;
  },
  async getSummaryReport() {
    const { data } = await api.get('/admin/reports/summary');
    return data;
  },
};
