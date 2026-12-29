import api from './api';

export const mapService = {
  async getGeoJson(filters = {}) {
    const cleanParams = Object.fromEntries(
      Object.entries(filters).filter(([, v]) => v !== '' && v !== null && v !== undefined)
    );
    const { data } = await api.get('/complaints/map', { params: cleanParams });
    return data;
  },
};
