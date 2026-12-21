import axios from 'axios';

const DEFAULT_AGENT_BASE_URL = 'http://127.0.0.1:8765';
const API_PREFIX = '/api/v1';

export function resolveApiBaseUrl() {
  const configured = import.meta?.env?.VITE_AGENT_API_URL;
  const root = configured ? configured.replace(/\/+$/, '') : DEFAULT_AGENT_BASE_URL;
  return `${root}${API_PREFIX}`;
}

export const apiClient = axios.create({
  baseURL: resolveApiBaseUrl(),
  timeout: 5000,
  headers: {
    'Content-Type': 'application/json',
  },
});

export function normalizeApiError(error) {
  if (error?.response) {
    const serverMessage = error.response.data?.error?.message;
    return serverMessage || `Agent returned HTTP ${error.response.status}`;
  }
  if (error?.code === 'ECONNABORTED') {
    return 'Request to local DevStation Agent timed out.';
  }
  if (error?.request) {
    return 'Unable to reach local DevStation Agent at 127.0.0.1:8765.';
  }
  return error?.message || 'Unexpected API communication error.';
}
