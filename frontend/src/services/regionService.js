import api from './api';

export const regionService = {
  // Public geography hierarchy
  async getHierarchy(params = {}) {
    const { data } = await api.get('/regions/hierarchy', { params });
    return data;
  },

  async getMunicipalityWards(municipalityId) {
    const { data } = await api.get(`/regions/municipalities/${municipalityId}/wards`);
    return data;
  },

  // Citizen location validation & region change requests
  async validateLocation(payload) {
    const { data } = await api.post('/regions/validate-location', payload);
    return data;
  },

  async getMyRegionChangeRequests() {
    const { data } = await api.get('/regions/change-requests/my');
    return data.requests || [];
  },

  async submitRegionChangeRequest(payload) {
    const { data } = await api.post('/regions/change-requests', payload);
    return data;
  },

  // Admin authorized regions, queue, feedback, regional settings, priority approval
  async getAuthorizedRegions() {
    const { data } = await api.get('/admin/authorized-regions');
    return data.regions || [];
  },

  async getRegionChangeRequests(params = {}) {
    const { data } = await api.get('/admin/region-change-requests', { params });
    return data.requests || [];
  },

  async reviewRegionChangeRequest(reqId, payload) {
    const { data } = await api.patch(`/admin/region-change-requests/${reqId}`, payload);
    return data;
  },

  async getRegionalSettings(municipalityId) {
    const params = municipalityId ? { municipality_id: municipalityId } : {};
    const { data } = await api.get('/admin/regional-settings', { params });
    return data.municipality;
  },

  async updateRegionalSettings(payload) {
    const { data } = await api.put('/admin/regional-settings', payload);
    return data;
  },

  async getQueue(params = {}) {
    const { data } = await api.get('/admin/queue', { params });
    return data;
  },

  async autoAssign(identifier) {
    const { data } = await api.post(`/admin/queue/auto-assign/${encodeURIComponent(identifier)}`);
    return data;
  },

  async approveAiPriority(identifier) {
    const { data } = await api.post(`/admin/complaints/${encodeURIComponent(identifier)}/priority/approve`);
    return data;
  },

  async getPriorityHistory(identifier) {
    const { data } = await api.get(`/complaints/${encodeURIComponent(identifier)}/priority-history`);
    return data;
  },

  async acceptComplaint(identifier) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/accept`);
    return data;
  },

  async acknowledgeComplaint(identifier) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/acknowledge`);
    return data;
  },

  async startWork(identifier, note = '') {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/start-work`, { note });
    return data;
  },

  // Admin & Super Admin SLA Monitoring APIs
  async getAdminSlaOverview(params = {}) {
    const { data } = await api.get('/admin/sla/overview', { params });
    return data;
  },

  async adminSendReminder(identifier, note = '') {
    const { data } = await api.post(`/admin/complaints/${encodeURIComponent(identifier)}/remind`, { note });
    return data;
  },

  async adminRecordDelayReason(identifier, reason) {
    const { data } = await api.patch(`/admin/complaints/${encodeURIComponent(identifier)}/delay-reason`, { reason });
    return data;
  },

  async adminEscalateToSuperAdmin(identifier, reason) {
    const { data } = await api.post(`/admin/complaints/${encodeURIComponent(identifier)}/escalate`, { reason });
    return data;
  },

  async saGetSlaOverview(params = {}) {
    const { data } = await api.get('/super-admin/sla/overview', { params });
    return data;
  },

  async saListOfficers(params = {}) {
    const { data } = await api.get('/super-admin/officers', { params });
    return data.officers || [];
  },

  async saSendReminder(identifier, note = '') {
    const { data } = await api.post(`/super-admin/complaints/${encodeURIComponent(identifier)}/remind`, { note });
    return data;
  },

  async saReassignComplaint(identifier, officer_id, note = '') {
    const { data } = await api.post(`/super-admin/complaints/${encodeURIComponent(identifier)}/reassign`, {
      officer_id,
      note,
    });
    return data;
  },

  async saRecordDelayReason(identifier, reason) {
    const { data } = await api.patch(`/super-admin/complaints/${encodeURIComponent(identifier)}/delay-reason`, { reason });
    return data;
  },

  async saRunSlaCheck() {
    const { data } = await api.post('/super-admin/sla/run-check');
    return data;
  },

  async requestReassignment(identifier, reason) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/request-reassignment`, { reason });
    return data;
  },

  // Feedback system
  async submitFeedback(payload) {
    const { data } = await api.post('/feedback', payload);
    return data;
  },

  async getMyFeedback() {
    const { data } = await api.get('/feedback/my');
    return data.feedback || [];
  },

  async getAdminFeedback(params = {}) {
    const { data } = await api.get('/admin/feedback', { params });
    return data;
  },

  async respondToFeedback(feedbackId, payload) {
    const { data } = await api.patch(`/admin/feedback/${feedbackId}`, payload);
    return data;
  },

  // Super Admin platform APIs
  async getSuperAdminOverview() {
    const { data } = await api.get('/super-admin/overview');
    return data;
  },

  async saListMunicipalities() {
    const { data } = await api.get('/super-admin/municipalities');
    return data.municipalities || [];
  },

  async saCreateMunicipality(payload) {
    const { data } = await api.post('/super-admin/municipalities', payload);
    return data;
  },

  async saUpdateMunicipality(id, payload) {
    const { data } = await api.put(`/super-admin/municipalities/${id}`, payload);
    return data;
  },

  async saCreateWard(municipalityId, payload) {
    const { data } = await api.post(`/super-admin/municipalities/${municipalityId}/wards`, payload);
    return data;
  },

  async saListAdmins() {
    const { data } = await api.get('/super-admin/admins');
    return data.admins || [];
  },

  async saCreateAdmin(payload) {
    const { data } = await api.post('/super-admin/admins', payload);
    return data;
  },

  async saAssignAdminRegion(adminId, payload) {
    const { data } = await api.post(`/super-admin/admins/${adminId}/regions`, payload);
    return data;
  },

  async saRevokeAdminRegion(adminId, permId) {
    const { data } = await api.delete(`/super-admin/admins/${adminId}/regions/${permId}`);
    return data;
  },

  async saToggleAdminStatus(adminId, is_active) {
    const { data } = await api.patch(`/super-admin/admins/${adminId}/status`, { is_active });
    return data;
  },

  async saListAuditLogs() {
    const { data } = await api.get('/super-admin/audit-logs');
    return data.logs || [];
  },
};
