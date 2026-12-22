import { apiClient, normalizeApiError } from './apiClient';

export async function fetchSupportedProviders() {
  try {
    const response = await apiClient.get('/hosting/providers');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchHostingConnections() {
  try {
    const response = await apiClient.get('/hosting/connections');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createHostingConnection(payload) {
  try {
    const response = await apiClient.post('/hosting/connections', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateHostingConnection(connectionId, payload) {
  try {
    const response = await apiClient.patch(`/hosting/connections/${connectionId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteHostingConnection(connectionId) {
  try {
    const response = await apiClient.delete(`/hosting/connections/${connectionId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function testHostingConnection(connectionId) {
  try {
    const response = await apiClient.post(`/hosting/connections/${connectionId}/test`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function syncHostingConnection(connectionId) {
  try {
    const response = await apiClient.post(`/hosting/connections/${connectionId}/sync`, null, {
      timeout: 30000,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchHostedProjects(params = {}) {
  try {
    const response = await apiClient.get('/hosting/projects', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function importHostedProjects(payload) {
  try {
    const response = await apiClient.post('/hosting/projects/import', payload, { timeout: 30000 });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchHostedProject(projectId) {
  try {
    const response = await apiClient.get(`/hosting/projects/${projectId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateHostedProject(projectId, payload) {
  try {
    const response = await apiClient.patch(`/hosting/projects/${projectId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteHostedProject(projectId) {
  try {
    const response = await apiClient.delete(`/hosting/projects/${projectId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function syncHostedProject(projectId) {
  try {
    const response = await apiClient.post(`/hosting/projects/${projectId}/sync`, null, {
      timeout: 30000,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDeployments(params = {}) {
  try {
    const response = await apiClient.get('/hosting/deployments', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDeploymentDetail(deploymentId) {
  try {
    const response = await apiClient.get(`/hosting/deployments/${deploymentId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function triggerProjectDeployment(projectId, payload) {
  try {
    const response = await apiClient.post(
      `/hosting/projects/${projectId}/deployments`,
      payload,
      { timeout: 30000 }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function refreshDeploymentStatus(deploymentId) {
  try {
    const response = await apiClient.post(`/hosting/deployments/${deploymentId}/refresh`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function cancelDeploymentRun(deploymentId, confirmCancel = true) {
  try {
    const response = await apiClient.post(`/hosting/deployments/${deploymentId}/cancel`, {
      confirm_cancel: confirmCancel,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDeploymentLogs(deploymentId) {
  try {
    const response = await apiClient.get(`/hosting/deployments/${deploymentId}/logs`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchHostedEnvVars(projectId) {
  try {
    const response = await apiClient.get(`/hosting/projects/${projectId}/environment-variables`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createHostedEnvVar(projectId, payload) {
  try {
    const response = await apiClient.post(
      `/hosting/projects/${projectId}/environment-variables`,
      payload
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateHostedEnvVar(variableId, payload) {
  try {
    const response = await apiClient.patch(`/hosting/environment-variables/${variableId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteHostedEnvVar(variableId) {
  try {
    const response = await apiClient.delete(`/hosting/environment-variables/${variableId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchHostingActivity(limit = 15) {
  try {
    const response = await apiClient.get('/hosting/activity', { params: { limit } });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function openHostingExternalUrl(url) {
  if (!url) return;
  if (typeof window !== 'undefined' && window.devstationDesktop?.openExternalUrl) {
    await window.devstationDesktop.openExternalUrl(url);
    return;
  }
  window.open(url, '_blank', 'noopener,noreferrer');
}
