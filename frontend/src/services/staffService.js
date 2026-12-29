import api from './api';

export const staffService = {
  async list(params = {}) {
    const cleanParams = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined)
    );
    const { data } = await api.get('/admin/staff', { params: cleanParams });
    return data;
  },

  async getById(staffId) {
    const { data } = await api.get(`/admin/staff/${staffId}`);
    return data.staff;
  },

  async create(payload) {
    const { data } = await api.post('/admin/staff', {
      full_name: payload.full_name,
      email: payload.email,
      phone: payload.phone || null,
      department_id: Number(payload.department_id),
      designation: payload.designation,
      temporary_password: payload.temporary_password || null,
    });
    return data;
  },

  async update(staffId, payload) {
    const { data } = await api.patch(`/admin/staff/${staffId}`, {
      ...(payload.full_name !== undefined ? { full_name: payload.full_name } : {}),
      ...(payload.phone !== undefined ? { phone: payload.phone || null } : {}),
      ...(payload.department_id !== undefined ? { department_id: Number(payload.department_id) } : {}),
      ...(payload.designation !== undefined ? { designation: payload.designation } : {}),
      ...(payload.is_active !== undefined ? { is_active: Boolean(payload.is_active) } : {}),
    });
    return data;
  },

  async setStatus(staffId, isActive) {
    const { data } = await api.patch(`/admin/staff/${staffId}/status`, {
      is_active: Boolean(isActive),
    });
    return data;
  },

  async resetPassword(staffId) {
    const { data } = await api.post(`/admin/staff/${staffId}/reset-password`);
    return data;
  },
};
