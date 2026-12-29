import axios from 'axios';

const API_BASE_URL = (import.meta.env.VITE_API_BASE_URL || '/api').trim().replace(/\/+$/, '');

export const TOKEN_KEYS = {
  access: 'civicfix_access_token',
  refresh: 'civicfix_refresh_token',
  activeRegion: 'civicfix_active_region_id',
};

export function getAccessToken() {
  return sessionStorage.getItem(TOKEN_KEYS.access);
}

export function getRefreshToken() {
  return sessionStorage.getItem(TOKEN_KEYS.refresh);
}

export function getActiveRegionId() {
  return sessionStorage.getItem(TOKEN_KEYS.activeRegion);
}

export function setActiveRegionId(regionId) {
  if (regionId !== null && regionId !== undefined && String(regionId) !== '') {
    sessionStorage.setItem(TOKEN_KEYS.activeRegion, String(regionId));
  } else {
    sessionStorage.removeItem(TOKEN_KEYS.activeRegion);
  }
}

export function setAuthTokens(accessToken, refreshToken) {
  if (accessToken) sessionStorage.setItem(TOKEN_KEYS.access, accessToken);
  if (refreshToken) sessionStorage.setItem(TOKEN_KEYS.refresh, refreshToken);
}

export function clearAuthTokens() {
  sessionStorage.removeItem(TOKEN_KEYS.access);
  sessionStorage.removeItem(TOKEN_KEYS.refresh);
  sessionStorage.removeItem(TOKEN_KEYS.activeRegion);
}

const api = axios.create({
  baseURL: API_BASE_URL,
  timeout: 20000,
});

// Attach JWT access token and active region header to outgoing requests
api.interceptors.request.use(
  (config) => {
    const token = getAccessToken();
    if (token && !config.headers.Authorization) {
      config.headers.Authorization = `Bearer ${token}`;
    }
    const regionId = getActiveRegionId();
    if (regionId && !config.headers['X-Active-Region-Id']) {
      config.headers['X-Active-Region-Id'] = regionId;
    }
    return config;
  },
  (error) => Promise.reject(error)
);

let isRefreshing = false;
let failedQueue = [];

function processQueue(error, newToken = null) {
  failedQueue.forEach((prom) => {
    if (error) prom.reject(error);
    else prom.resolve(newToken);
  });
  failedQueue = [];
}

// Handle 401 token expiration with automatic refresh retry
api.interceptors.response.use(
  (response) => response,
  async (error) => {
    const originalRequest = error.config;
    const status = error.response?.status;
    const url = originalRequest?.url || '';

    const isAuthRoute =
      url.includes('/auth/login') ||
      url.includes('/auth/admin-login') ||
      url.includes('/auth/officer-login') ||
      url.includes('/auth/register') ||
      url.includes('/auth/google') ||
      url.includes('/auth/refresh');

    if (status === 401 && !originalRequest?._retry && !isAuthRoute) {
      const refreshToken = getRefreshToken();
      if (!refreshToken) {
        clearAuthTokens();
        window.dispatchEvent(new CustomEvent('civicfix:session-expired'));
        return Promise.reject(error);
      }

      if (isRefreshing) {
        return new Promise((resolve, reject) => {
          failedQueue.push({ resolve, reject });
        }).then((token) => {
          originalRequest.headers.Authorization = `Bearer ${token}`;
          return api(originalRequest);
        });
      }

      originalRequest._retry = true;
      isRefreshing = true;

      try {
        const res = await axios.post(
          `${API_BASE_URL}/auth/refresh`,
          {},
          { headers: { Authorization: `Bearer ${refreshToken}` } }
        );
        const newAccessToken = res.data?.access_token;
        if (!newAccessToken) throw new Error('Refresh failed');

        setAuthTokens(newAccessToken, null);
        api.defaults.headers.common.Authorization = `Bearer ${newAccessToken}`;
        processQueue(null, newAccessToken);
        originalRequest.headers.Authorization = `Bearer ${newAccessToken}`;
        return api(originalRequest);
      } catch (refreshError) {
        processQueue(refreshError, null);
        clearAuthTokens();
        window.dispatchEvent(new CustomEvent('civicfix:session-expired'));
        return Promise.reject(refreshError);
      } finally {
        isRefreshing = false;
      }
    }

    return Promise.reject(error);
  }
);

export default api;
