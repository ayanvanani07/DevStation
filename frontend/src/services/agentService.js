import { apiClient, normalizeApiError } from './apiClient';

export async function fetchAgentHealth() {
  try {
    const response = await apiClient.get('/health');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchAgentVersion() {
  try {
    const response = await apiClient.get('/version');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchAgentCompatibility(params = {}) {
  try {
    const response = await apiClient.get('/system/compatibility', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
