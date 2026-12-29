import api from './api';

export const complaintService = {
  async list(params = {}) {
    const cleanParams = Object.fromEntries(
      Object.entries(params).filter(([, v]) => v !== '' && v !== null && v !== undefined)
    );
    const { data } = await api.get('/complaints', { params: cleanParams });
    return data;
  },

  async getByIdentifier(identifier) {
    const { data } = await api.get(`/complaints/${encodeURIComponent(identifier)}`);
    return data.complaint;
  },

  async submit(formFields, imageFiles = [], onProgress = null) {
    const files = Array.isArray(imageFiles)
      ? imageFiles.filter(Boolean)
      : imageFiles
        ? [imageFiles]
        : [];

    if (files.length > 0) {
      const formData = new FormData();
      Object.entries(formFields).forEach(([key, value]) => {
        if (value !== '' && value !== null && value !== undefined) {
          formData.append(key, String(value));
        }
      });
      files.forEach((f) => formData.append('images', f));
      const { data } = await api.post('/complaints', formData, {
        headers: { 'Content-Type': 'multipart/form-data' },
        onUploadProgress: onProgress
          ? (evt) => {
              if (evt.total) {
                onProgress(Math.round((evt.loaded * 100) / evt.total));
              }
            }
          : undefined,
      });
      return data;
    }
    const { data } = await api.post('/complaints', formFields);
    return data;
  },

  async withdraw(identifier, reason = '') {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/withdraw`, {
      reason: reason || '',
    });
    return data;
  },

  async support(identifier) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/support`);
    return data;
  },

  async reopen(identifier, reason) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/reopen`, {
      reason,
    });
    return data;
  },

  async overridePriority(identifier, { priority, reason }) {
    const { data } = await api.patch(`/admin/complaints/${encodeURIComponent(identifier)}/priority`, {
      priority,
      reason,
    });
    return data;
  },

  async submitFeedback(identifier, { rating, is_resolved_confirmed, comment }) {
    const { data } = await api.post(`/complaints/${encodeURIComponent(identifier)}/feedback`, {
      rating: Number(rating),
      is_resolved_confirmed: Boolean(is_resolved_confirmed),
      comment: comment || null,
    });
    return data;
  },
};
