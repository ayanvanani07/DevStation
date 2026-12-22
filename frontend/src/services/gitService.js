import { apiClient, normalizeApiError } from './apiClient';

export async function fetchRepositories(projectId = null) {
  try {
    const response = await apiClient.get('/git/repositories', {
      params: projectId ? { project_id: projectId } : {},
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function discoverRepositories() {
  try {
    const response = await apiClient.post('/git/repositories/discover');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function registerRepository(payload) {
  try {
    const response = await apiClient.post('/git/repositories', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRepositoryOverview(repositoryId) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function unregisterRepository(repositoryId) {
  try {
    const response = await apiClient.delete(`/git/repositories/${repositoryId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function refreshRepository(repositoryId) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/refresh`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function openRepositoryFolder(repositoryId) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/open-folder`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRepositoryChanges(repositoryId) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/changes`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRepositoryDiff(repositoryId, { path, staged = false, commitHash } = {}) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/diff`, {
      params: {
        ...(path ? { path } : {}),
        staged,
        ...(commitHash ? { commit_hash: commitHash } : {}),
      },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function stageFiles(repositoryId, { paths = [], all = false }) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/stage`, {
      paths,
      all,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function unstageFiles(repositoryId, { paths = [], all = false }) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/unstage`, {
      paths,
      all,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function discardFiles(repositoryId, { paths, includeUntracked = false, confirmed = true }) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/discard`, {
      paths,
      include_untracked: includeUntracked,
      confirmed,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchCommits(
  repositoryId,
  { search = '', branch = '', author = '', since = '', until = '', limit = 30, offset = 0 } = {}
) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/commits`, {
      params: {
        ...(search ? { search } : {}),
        ...(branch ? { branch } : {}),
        ...(author ? { author } : {}),
        ...(since ? { since } : {}),
        ...(until ? { until } : {}),
        limit,
        offset,
      },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function compareCommits(repositoryId, base, target) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/commits/compare`, {
      params: { base, target },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchCommitDetail(repositoryId, commitHash) {
  try {
    const response = await apiClient.get(
      `/git/repositories/${repositoryId}/commits/${encodeURIComponent(commitHash)}`
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createCommit(
  repositoryId,
  { message, description = '', amend = false, confirmAmend = false }
) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/commits`, {
      message,
      ...(description ? { description } : {}),
      amend,
      confirm_amend: confirmAmend,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchBranches(repositoryId, { compareBase, compareTarget } = {}) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/branches`, {
      params: {
        ...(compareBase ? { compare_base: compareBase } : {}),
        ...(compareTarget ? { compare_target: compareTarget } : {}),
      },
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createBranch(repositoryId, payload) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/branches`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function checkoutBranch(repositoryId, branchName, track = false) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/checkout`, {
      branch_name: branchName,
      track,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function renameBranch(repositoryId, oldName, newName) {
  try {
    const response = await apiClient.patch(
      `/git/repositories/${repositoryId}/branches/${encodeURIComponent(oldName)}`,
      { new_name: newName }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteBranch(repositoryId, branchName, force = false) {
  try {
    const response = await apiClient.delete(
      `/git/repositories/${repositoryId}/branches/${encodeURIComponent(branchName)}`,
      { params: { force } }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRemotes(repositoryId) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/remotes`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function addRemote(repositoryId, payload) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/remotes`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateRemote(repositoryId, remoteName, url) {
  try {
    const response = await apiClient.patch(
      `/git/repositories/${repositoryId}/remotes/${encodeURIComponent(remoteName)}`,
      { url }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function removeRemote(repositoryId, remoteName) {
  try {
    const response = await apiClient.delete(
      `/git/repositories/${repositoryId}/remotes/${encodeURIComponent(remoteName)}`
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRemote(repositoryId, payload = { all_remotes: true }) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/fetch`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function pullRemote(repositoryId, payload = {}) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/pull`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function pushRemote(repositoryId, payload = {}) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/push`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchTags(repositoryId) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/tags`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createTag(repositoryId, payload) {
  try {
    const response = await apiClient.post(`/git/repositories/${repositoryId}/tags`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteTag(repositoryId, tagName) {
  try {
    const response = await apiClient.delete(
      `/git/repositories/${repositoryId}/tags/${encodeURIComponent(tagName)}`
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function pushTag(repositoryId, tagName, { remote = 'origin', confirm = true } = {}) {
  try {
    const response = await apiClient.post(
      `/git/repositories/${repositoryId}/tags/${encodeURIComponent(tagName)}/push`,
      { remote, confirm }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchRepositoryUtilities(repositoryId) {
  try {
    const response = await apiClient.get(`/git/repositories/${repositoryId}/utilities`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
