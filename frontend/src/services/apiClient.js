import axios from 'axios';
import {
  clearPairedWebTokens,
  getAgentRootUrl,
  getAuthHeaders,
  isDesktopClient,
  readCookie,
  setPairedWebTokens,
} from './authSessionStore';

const API_PREFIX = '/api/v1';

export function resolveApiBaseUrl() {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  return `${root}${API_PREFIX}`;
}

export const apiClient = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 5000,
  withCredentials: true,
  headers: {
    'Content-Type': 'application/json',
  },
});

apiClient.interceptors.request.use((config) => {
  config.baseURL = resolveApiBaseUrl();
  const authHeaders = getAuthHeaders();
  config.headers = config.headers || {};
  Object.entries(authHeaders).forEach(([k, v]) => {
    if (!config.headers[k]) {
      config.headers[k] = v;
    }
  });
  return config;
});

let refreshPromise = null;

apiClient.interceptors.response.use(
  (response) => response,
  async (error) => {
    const status = error?.response?.status;
    const originalRequest = error?.config;
    const url = originalRequest?.url || '';
    const canAttemptRefresh =
      status === 401 &&
      !isDesktopClient() &&
      originalRequest &&
      !originalRequest._retried &&
      !url.includes('/auth/refresh') &&
      !url.includes('/pairing/');

    if (canAttemptRefresh) {
      originalRequest._retried = true;
      try {
        if (!refreshPromise) {
          const csrf = readCookie('devstation_csrf');
          refreshPromise = axios
            .post(
              `${resolveApiBaseUrl()}/auth/refresh`,
              {},
              {
                withCredentials: true,
                headers: {
                  'X-DevStation-Client': 'web',
                  ...(csrf ? { 'X-CSRF-Token': csrf } : {}),
                },
              }
            )
            .finally(() => {
              refreshPromise = null;
            });
        }
        const res = await refreshPromise;
        setPairedWebTokens({
          accessToken: res.data.access_token,
          csrfToken: res.data.csrf_token,
          device: res.data.device,
        });
        originalRequest.headers = {
          ...(originalRequest.headers || {}),
          Authorization: `Bearer ${res.data.access_token}`,
        };
        return apiClient.request(originalRequest);
      } catch {
        clearPairedWebTokens();
      }
    }
    return Promise.reject(error);
  }
);

export function normalizeApiError(error) {
  if (error?.response) {
    const serverMessage = error.response.data?.error?.message || error.response.data?.detail;
    return serverMessage || `Agent returned HTTP ${error.response.status}`;
  }
  if (error?.code === 'ECONNABORTED') {
    return 'Request to local DevStation Agent timed out.';
  }
  if (error?.request) {
    return `Unable to reach DevStation Agent at ${getAgentRootUrl()}.`;
  }
  return error?.message || 'Unexpected API communication error.';
}
