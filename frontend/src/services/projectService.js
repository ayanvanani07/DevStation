import { apiClient, normalizeApiError } from './apiClient';

export async function fetchProjects(params = {}) {
  try {
    const response = await apiClient.get('/projects', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchAvailableEditors() {
  try {
    const response = await apiClient.get('/projects/editors');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectProjectPath(path) {
  try {
    const response = await apiClient.post('/projects/inspect', { path });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createProject(payload) {
  try {
    const response = await apiClient.post('/projects', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchProjectDetails(projectId) {
  try {
    const response = await apiClient.get(`/projects/${projectId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateProject(projectId, payload) {
  try {
    const response = await apiClient.patch(`/projects/${projectId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteProject(projectId) {
  try {
    const response = await apiClient.delete(`/projects/${projectId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function refreshProject(projectId) {
  try {
    const response = await apiClient.post(`/projects/${projectId}/refresh`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function toggleProjectFavorite(projectId, isFavorite) {
  try {
    const response = await apiClient.post(`/projects/${projectId}/favorite`, {
      is_favorite: isFavorite,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchProjectStructure(projectId, path = '', preview = false) {
  try {
    const response = await apiClient.get(`/projects/${projectId}/structure`, {
      params: { path, preview },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchProjectGit(projectId) {
  try {
    const response = await apiClient.get(`/projects/${projectId}/git`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function openProjectFolder(projectId) {
  try {
    const response = await apiClient.post(`/projects/${projectId}/open-folder`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function openProjectEditor(projectId, editorId = null) {
  try {
    const response = await apiClient.post(`/projects/${projectId}/open-editor`, {
      editor_id: editorId,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
