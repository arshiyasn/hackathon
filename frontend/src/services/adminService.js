import api from './api';

export const adminService = {
  async assignDepartment(identifier, { department_id, assigned_officer_id, priority, note }) {
    const { data } = await api.patch(
      `/admin/complaints/${encodeURIComponent(identifier)}/assign`,
      {
        department_id: Number(department_id),
        assigned_officer_id: assigned_officer_id ? Number(assigned_officer_id) : null,
        priority: priority || null,
        note: note || null,
      }
    );
    return data;
  },

  async updateStatus(
    identifier,
    { status, note, inspection_notes, resolution_notes },
    resolutionImageFiles = []
  ) {
    const files = Array.isArray(resolutionImageFiles)
      ? resolutionImageFiles.filter(Boolean)
      : resolutionImageFiles
        ? [resolutionImageFiles]
        : [];

    if (files.length > 0) {
      const formData = new FormData();
      formData.append('status', status);
      if (note) formData.append('note', note);
      if (inspection_notes !== undefined && inspection_notes !== null) {
        formData.append('inspection_notes', inspection_notes);
      }
      if (resolution_notes !== undefined && resolution_notes !== null) {
        formData.append('resolution_notes', resolution_notes);
      }
      files.forEach((f) => formData.append('resolution_images', f));
      const { data } = await api.patch(
        `/admin/complaints/${encodeURIComponent(identifier)}/status`,
        formData,
        { headers: { 'Content-Type': 'multipart/form-data' } }
      );
      return data;
    }

    const { data } = await api.patch(
      `/admin/complaints/${encodeURIComponent(identifier)}/status`,
      {
        status,
        note: note || null,
        inspection_notes: inspection_notes ?? null,
        resolution_notes: resolution_notes ?? null,
      }
    );
    return data;
  },
};
