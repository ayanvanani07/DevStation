import { apiClient, normalizeApiError } from './apiClient';

export async function fetchWorkspaces(params = {}) {
  try {
    const response = await apiClient.get('/workspaces', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createWorkspace(payload) {
  try {
    const response = await apiClient.post('/workspaces', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchWorkspaceDetails(workspaceId, search = '') {
  try {
    const response = await apiClient.get(`/workspaces/${workspaceId}`, {
      params: search ? { search } : {},
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateWorkspace(workspaceId, payload) {
  try {
    const response = await apiClient.patch(`/workspaces/${workspaceId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteWorkspace(workspaceId) {
  try {
    const response = await apiClient.delete(`/workspaces/${workspaceId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function addProjectsToWorkspace(workspaceId, projectIds) {
  try {
    const response = await apiClient.post(`/workspaces/${workspaceId}/projects`, {
      project_ids: projectIds,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeProjectFromWorkspace(workspaceId, projectId) {
  try {
    const response = await apiClient.delete(`/workspaces/${workspaceId}/projects/${projectId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
