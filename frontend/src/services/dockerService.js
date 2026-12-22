import { apiClient, normalizeApiError } from './apiClient';

export async function fetchDockerStatus() {
  try {
    const res = await apiClient.get('/docker/status');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerInfo() {
  try {
    const res = await apiClient.get('/docker/info');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerContexts() {
  try {
    const res = await apiClient.get('/docker/contexts');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function switchDockerContext(contextName, confirmSwitch = true) {
  try {
    const res = await apiClient.post('/docker/contexts/switch', {
      context_name: contextName,
      confirm_switch: confirmSwitch,
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerActivity(limit = 15) {
  try {
    const res = await apiClient.get('/docker/activity', { params: { limit } });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchContainers(all = true) {
  try {
    const res = await apiClient.get('/docker/containers', { params: { all } });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectContainer(containerId) {
  try {
    const res = await apiClient.get(`/docker/containers/${encodeURIComponent(containerId)}`);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function runContainerAction(containerId, action) {
  try {
    const res = await apiClient.post(
      `/docker/containers/${encodeURIComponent(containerId)}/${action}`
    );
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeContainer(containerId, { force = false, confirmRemove = true } = {}) {
  try {
    const res = await apiClient.delete(`/docker/containers/${encodeURIComponent(containerId)}`, {
      data: { force, confirm_remove: confirmRemove },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchContainerLogs(containerId, tail = 200) {
  try {
    const res = await apiClient.get(`/docker/containers/${encodeURIComponent(containerId)}/logs`, {
      params: { tail },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchContainerStats(containerId) {
  try {
    const res = await apiClient.get(`/docker/containers/${encodeURIComponent(containerId)}/stats`);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function execInContainer(containerId, payload) {
  try {
    const res = await apiClient.post(
      `/docker/containers/${encodeURIComponent(containerId)}/exec`,
      payload,
      { timeout: 65000 }
    );
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerImages(search = '') {
  try {
    const res = await apiClient.get('/docker/images', {
      params: search ? { search } : {},
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectDockerImage(imageId) {
  try {
    const res = await apiClient.get(`/docker/images/${encodeURIComponent(imageId)}`);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function pullDockerImage(image) {
  try {
    const res = await apiClient.post('/docker/images/pull', { image }, { timeout: 125000 });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeDockerImage(imageId, { force = false, confirmRemove = true } = {}) {
  try {
    const res = await apiClient.delete(`/docker/images/${encodeURIComponent(imageId)}`, {
      data: { force, confirm_remove: confirmRemove },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerVolumes() {
  try {
    const res = await apiClient.get('/docker/volumes');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectDockerVolume(volumeName) {
  try {
    const res = await apiClient.get(`/docker/volumes/${encodeURIComponent(volumeName)}`);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createDockerVolume(payload) {
  try {
    const res = await apiClient.post('/docker/volumes', payload);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeDockerVolume(
  volumeName,
  { force = false, confirmPermanentDataLoss = true } = {}
) {
  try {
    const res = await apiClient.delete(`/docker/volumes/${encodeURIComponent(volumeName)}`, {
      data: { force, confirm_permanent_data_loss: confirmPermanentDataLoss },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDockerNetworks() {
  try {
    const res = await apiClient.get('/docker/networks');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectDockerNetwork(networkId) {
  try {
    const res = await apiClient.get(`/docker/networks/${encodeURIComponent(networkId)}`);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createDockerNetwork(payload) {
  try {
    const res = await apiClient.post('/docker/networks', payload);
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeDockerNetwork(networkId, confirmRemove = true) {
  try {
    const res = await apiClient.delete(`/docker/networks/${encodeURIComponent(networkId)}`, {
      data: { confirm_remove: confirmRemove },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchComposeProjects() {
  try {
    const res = await apiClient.get('/docker/compose/projects');
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectComposeProject(projectId) {
  try {
    const res = await apiClient.post('/docker/compose/inspect', { project_id: projectId });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function runComposeOperation(operation, payload) {
  try {
    const res = await apiClient.post(`/docker/compose/${operation}`, payload, {
      timeout: 125000,
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchComposeLogs(projectId, service = null, tail = 200) {
  try {
    const res = await apiClient.get('/docker/compose/logs', {
      params: {
        project_id: projectId,
        ...(service ? { service } : {}),
        tail,
      },
    });
    return res.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
