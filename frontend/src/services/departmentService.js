import api from './api';

export const departmentService = {
  async list(includeStats = true) {
    const { data } = await api.get('/departments', {
      params: { include_stats: includeStats ? 1 : 0 },
    });
    return data.departments;
  },

  async create(payload) {
    const { data } = await api.post('/departments', payload);
    return data;
  },

  async update(departmentId, payload) {
    const { data } = await api.put(`/departments/${departmentId}`, payload);
    return data;
  },
};
