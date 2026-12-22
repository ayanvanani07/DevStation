import { apiClient, normalizeApiError } from './apiClient';

export async function executeApiRequest(payload) {
  try {
    const response = await apiClient.post('/api-workbench/execute', payload, {
      timeout: 65000,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function validateApiRequest(payload) {
  try {
    const response = await apiClient.post('/api-workbench/validate', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchApiCollections(search = '') {
  try {
    const response = await apiClient.get('/api-workbench/collections', {
      params: search ? { search } : {},
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createApiCollection(payload) {
  try {
    const response = await apiClient.post('/api-workbench/collections', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateApiCollection(collectionId, payload) {
  try {
    const response = await apiClient.patch(`/api-workbench/collections/${collectionId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteApiCollection(collectionId) {
  try {
    const response = await apiClient.delete(`/api-workbench/collections/${collectionId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createApiFolder(collectionId, payload) {
  try {
    const response = await apiClient.post(
      `/api-workbench/collections/${collectionId}/folders`,
      payload
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchSavedRequests(params = {}) {
  try {
    const response = await apiClient.get('/api-workbench/requests', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchSavedRequest(requestId) {
  try {
    const response = await apiClient.get(`/api-workbench/requests/${requestId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function saveApiRequest(payload) {
  try {
    const response = await apiClient.post('/api-workbench/requests', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateSavedApiRequest(requestId, payload) {
  try {
    const response = await apiClient.patch(`/api-workbench/requests/${requestId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteSavedApiRequest(requestId) {
  try {
    const response = await apiClient.delete(`/api-workbench/requests/${requestId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function duplicateSavedApiRequest(requestId) {
  try {
    const response = await apiClient.post(`/api-workbench/requests/${requestId}/duplicate`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchApiEnvironments() {
  try {
    const response = await apiClient.get('/api-workbench/environments');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createApiEnvironment(payload) {
  try {
    const response = await apiClient.post('/api-workbench/environments', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateApiEnvironment(environmentId, payload) {
  try {
    const response = await apiClient.patch(
      `/api-workbench/environments/${environmentId}`,
      payload
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteApiEnvironment(environmentId) {
  try {
    const response = await apiClient.delete(`/api-workbench/environments/${environmentId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function activateApiEnvironment(environmentId) {
  try {
    const response = await apiClient.post(
      `/api-workbench/environments/${environmentId}/activate`
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchApiHistory(params = {}) {
  try {
    const response = await apiClient.get('/api-workbench/history', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchApiHistoryDetail(historyId) {
  try {
    const response = await apiClient.get(`/api-workbench/history/${historyId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteApiHistoryEntry(historyId) {
  try {
    const response = await apiClient.delete(`/api-workbench/history/${historyId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function clearApiHistory() {
  try {
    const response = await apiClient.delete('/api-workbench/history');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function importApiCollection(payload) {
  try {
    const response = await apiClient.post('/api-workbench/import', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function exportApiCollection(payload) {
  try {
    const response = await apiClient.post('/api-workbench/export', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
