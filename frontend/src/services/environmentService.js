import { apiClient, normalizeApiError } from './apiClient';

export async function fetchEnvironmentOverview() {
  try {
    const response = await apiClient.get('/environment');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function triggerEnvironmentScan() {
  try {
    const response = await apiClient.post('/environment/scan');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchEnvironmentTool(toolId, refresh = true) {
  try {
    const response = await apiClient.get(`/environment/tools/${toolId}`, {
      params: { refresh },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchPythonInterpreters() {
  try {
    const response = await apiClient.get('/environment/python/interpreters');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchNodeVersions() {
  try {
    const response = await apiClient.get('/environment/node/versions');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
