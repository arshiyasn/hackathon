import api from './api';

export const aiService = {
  async getVerificationHistory(identifier) {
    const { data } = await api.get(`/complaints/${encodeURIComponent(identifier)}/verifications`);
    return data;
  },

  async reverify(identifier) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/reverify`);
    return data;
  },

  async getCapabilities() {
    const { data } = await api.get('/health');
    return data;
  },
};
