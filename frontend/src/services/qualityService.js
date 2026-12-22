import { apiClient, normalizeApiError } from './apiClient';

const LONG_TIMEOUT = 180000;

async function request(fn) {
  try {
    const res = await fn();
    return res.data;
  } catch (err) {
    throw new Error(normalizeApiError(err), { cause: err });
  }
}

export function statusBadgeVariant(status) {
  if (!status) return 'neutral';
  const low = String(status).toLowerCase();
  if (['healthy', 'passed', 'clean', 'formatted'].includes(low)) return 'success';
  if (['needs attention', 'needs formatting', 'running', 'queued', 'warning'].includes(low)) return 'warning';
  if (['failing', 'failed', 'error'].includes(low)) return 'danger';
  return 'neutral';
}

export function getQualityDashboard() {
  return request(() => apiClient.get('/quality/dashboard'));
}

export function getProjectQualitySummary(projectId) {
  return request(() => apiClient.get(`/quality/projects/${projectId}/summary`));
}

export function getProjectTools(projectId) {
  return request(() => apiClient.get(`/quality/projects/${projectId}/tools`, { timeout: 15000 }));
}

export function scanProjectTools(projectId) {
  return request(() => apiClient.post(`/quality/projects/${projectId}/scan`, {}, { timeout: 25000 }));
}

export function runProjectTests(projectId, payload) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/tests/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function listTestRuns(params = {}) {
  return request(() => apiClient.get('/quality/tests', { params }));
}

export function getTestRun(runId) {
  return request(() => apiClient.get(`/quality/tests/${runId}`));
}

export function cancelTestRun(runId) {
  return request(() => apiClient.post(`/quality/tests/${runId}/cancel`));
}

export function rerunTestRun(runId, asyncRun = false) {
  return request(() =>
    apiClient.post(`/quality/tests/${runId}/rerun`, {}, { params: { async_run: asyncRun }, timeout: LONG_TIMEOUT })
  );
}

export function deleteTestRun(runId) {
  return request(() => apiClient.delete(`/quality/tests/${runId}`));
}

export function clearTestHistory(projectId = null) {
  return request(() =>
    apiClient.delete('/quality/tests', {
      params: projectId ? { project_id: projectId } : {},
    })
  );
}

export function getProjectCoverage(projectId) {
  return request(() => apiClient.get(`/quality/projects/${projectId}/coverage`));
}

export function runProjectCoverage(projectId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/coverage/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function runProjectLint(projectId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/lint/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function listProjectFindings(projectId, params = {}) {
  return request(() => apiClient.get(`/quality/projects/${projectId}/findings`, { params }));
}

export function checkProjectFormatting(projectId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/format/check`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function runProjectFormatting(projectId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/format/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function runProjectTypeCheck(projectId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/projects/${projectId}/types/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function listQualityProfiles(projectId = null) {
  return request(() =>
    apiClient.get('/quality/profiles', {
      params: projectId ? { project_id: projectId } : {},
    })
  );
}

export function createQualityProfile(payload) {
  return request(() => apiClient.post('/quality/profiles', payload));
}

export function updateQualityProfile(profileId, payload) {
  return request(() => apiClient.patch(`/quality/profiles/${profileId}`, payload));
}

export function deleteQualityProfile(profileId) {
  return request(() => apiClient.delete(`/quality/profiles/${profileId}`));
}

export function runQualityProfile(profileId, payload = {}) {
  return request(() =>
    apiClient.post(`/quality/profiles/${profileId}/run`, payload, { timeout: LONG_TIMEOUT })
  );
}

export function openProjectInEditor(projectId) {
  return request(() => apiClient.post(`/projects/${projectId}/open-editor`, {}));
}
