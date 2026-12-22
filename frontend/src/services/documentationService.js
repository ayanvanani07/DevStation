import { apiClient, normalizeApiError } from './apiClient';

async function request(fn) {
  try {
    const res = await fn();
    return res.data;
  } catch (err) {
    throw new Error(normalizeApiError(err), { cause: err });
  }
}

export function listProjectDocFiles(projectId, ignoreDirs = '') {
  return request(() =>
    apiClient.get(`/documentation/projects/${projectId}/files`, {
      params: ignoreDirs ? { ignore_dirs: ignoreDirs } : {},
      timeout: 20000,
    })
  );
}

export function getProjectDocTree(projectId, ignoreDirs = '') {
  return request(() =>
    apiClient.get(`/documentation/projects/${projectId}/tree`, {
      params: ignoreDirs ? { ignore_dirs: ignoreDirs } : {},
      timeout: 20000,
    })
  );
}

export function refreshProjectDocFiles(projectId, ignoreDirs = '') {
  return request(() =>
    apiClient.post(
      `/documentation/projects/${projectId}/refresh`,
      {},
      { params: ignoreDirs ? { ignore_dirs: ignoreDirs } : {}, timeout: 25000 }
    )
  );
}

export function searchDocumentation(q, params = {}) {
  return request(() =>
    apiClient.get('/documentation/search', { params: { q, ...params } })
  );
}

export function getProjectConfigurations(projectId) {
  return request(() => apiClient.get(`/documentation/projects/${projectId}/configurations`));
}

export function listRecentDocHistory(projectId = null, limit = 20) {
  return request(() =>
    apiClient.get('/documentation/files', {
      params: { ...(projectId ? { project_id: projectId } : {}), limit },
    })
  );
}

export function readDocFile(projectId, filePath) {
  return request(() =>
    apiClient.get('/documentation/file', {
      params: { project_id: projectId, path: filePath },
    })
  );
}

export function saveDocFile(payload) {
  return request(() => apiClient.put('/documentation/file', payload));
}

export function createDocFile(payload) {
  return request(() => apiClient.post('/documentation/file/create', payload));
}

export function previewMarkdown(payload) {
  return request(() => apiClient.post('/documentation/file/preview', payload));
}

export function listDocTemplates() {
  return request(() => apiClient.get('/documentation/templates'));
}

export function previewGeneratedDoc(payload) {
  return request(() => apiClient.post('/documentation/generate/preview', payload));
}

export function generateAndSaveDoc(payload) {
  return request(() => apiClient.post('/documentation/generate', payload));
}

export function listProjectOpenApiDocs(projectId) {
  return request(() => apiClient.get(`/documentation/projects/${projectId}/openapi`));
}

export function inspectOpenApiDocument(documentId) {
  return request(() => apiClient.get(`/documentation/openapi/${documentId}`));
}

export function validateOpenApiSpec(content, sourceName = 'custom-openapi') {
  return request(() =>
    apiClient.post('/documentation/openapi/validate', { content, source_name: sourceName })
  );
}

export function listSnippets(params = {}) {
  return request(() => apiClient.get('/snippets', { params }));
}

export function getSnippet(snippetId) {
  return request(() => apiClient.get(`/snippets/${snippetId}`));
}

export function createSnippet(payload) {
  return request(() => apiClient.post('/snippets', payload));
}

export function updateSnippet(snippetId, payload) {
  return request(() => apiClient.patch(`/snippets/${snippetId}`, payload));
}

export function deleteSnippet(snippetId) {
  return request(() => apiClient.delete(`/snippets/${snippetId}`));
}

export function exportSnippets(format = 'json') {
  return request(() => apiClient.get('/snippets/export', { params: { format } }));
}

export function runYamlUtility(content, mode) {
  return request(() => apiClient.post('/utilities/yaml', { content, mode }));
}

export function runHashUtility(text, algorithm) {
  return request(() => apiClient.post('/utilities/hash', { text, algorithm }));
}

export function runRegexUtility(pattern, text, flags = '') {
  return request(() => apiClient.post('/utilities/regex', { pattern, text, flags }));
}

export function runJwtDecodeUtility(token) {
  return request(() => apiClient.post('/utilities/jwt/decode', { token }));
}

export function openProjectExternalEditor(projectId) {
  return request(() => apiClient.post(`/projects/${projectId}/open-editor`, {}));
}
