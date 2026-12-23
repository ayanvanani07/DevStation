import { apiClient, normalizeApiError } from './apiClient';
import { getAgentRootUrl, getAuthHeaders } from './authSessionStore';

export async function fetchProviderTypes() {
  const { data } = await apiClient.get('/ai/providers/types');
  return data;
}

export async function fetchAIProviders() {
  const { data } = await apiClient.get('/ai/providers');
  return data;
}

export async function createAIProvider(payload) {
  const { data } = await apiClient.post('/ai/providers', payload);
  return data;
}

export async function updateAIProvider(providerId, payload) {
  const { data } = await apiClient.patch(`/ai/providers/${providerId}`, payload);
  return data;
}

export async function testAIProvider(providerId) {
  const { data } = await apiClient.post(`/ai/providers/${providerId}/test`, {}, { timeout: 15000 });
  return data;
}

export async function deleteAIProvider(providerId) {
  const { data } = await apiClient.delete(`/ai/providers/${providerId}`);
  return data;
}

export async function fetchAIModels() {
  const { data } = await apiClient.get('/ai/models/available');
  return data;
}

export async function fetchAIModes() {
  const { data } = await apiClient.get('/ai/modes');
  return data;
}

export async function fetchAISettings() {
  const { data } = await apiClient.get('/ai/settings');
  return data;
}

export async function updateAISettings(payload) {
  const { data } = await apiClient.put('/ai/settings', payload);
  return data;
}

export async function fetchAIConversations(params = {}) {
  const { data } = await apiClient.get('/ai/conversations', { params });
  return data;
}

export async function createAIConversation(payload = {}) {
  const { data } = await apiClient.post('/ai/conversations', payload);
  return data;
}

export async function fetchAIConversation(conversationId) {
  const { data } = await apiClient.get(`/ai/conversations/${conversationId}`);
  return data;
}

export async function updateAIConversation(conversationId, payload) {
  const { data } = await apiClient.patch(`/ai/conversations/${conversationId}`, payload);
  return data;
}

export async function deleteAIConversation(conversationId) {
  const { data } = await apiClient.delete(`/ai/conversations/${conversationId}`);
  return data;
}

export function getConversationExportUrl(conversationId) {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  return `${root}/api/v1/ai/conversations/${conversationId}/export`;
}

export async function sendAIMessage(conversationId, payload) {
  const { data } = await apiClient.post(`/ai/conversations/${conversationId}/messages`, payload, {
    timeout: 65000,
  });
  return data;
}

export async function cancelAIStream(conversationId) {
  const { data } = await apiClient.post(`/ai/conversations/${conversationId}/cancel`);
  return data;
}

async function postSseStream(path, payload, { signal, onEvent } = {}) {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  const url = `${root}/api/v1${path}`;
  const resp = await fetch(url, {
    method: 'POST',
    credentials: 'include',
    signal,
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(payload || {}),
  });
  if (!resp.ok) {
    let detail = `Agent returned HTTP ${resp.status}`;
    try {
      const errJson = await resp.json();
      detail = errJson?.error?.message || errJson?.detail || detail;
    } catch {
      // Ignore parse error
    }
    throw new Error(detail);
  }
  if (!resp.body) return { fallbackRequired: true };

  const reader = resp.body.getReader();
  const decoder = new TextDecoder('utf-8');
  let buffer = '';

  while (true) {
    const { done, value } = await reader.read();
    if (done) break;
    buffer += decoder.decode(value, { stream: true });
    const lines = buffer.split(/\r?\n/);
    buffer = lines.pop() || '';
    for (const rawLine of lines) {
      const line = rawLine.trim();
      if (!line.startsWith('data:')) continue;
      try {
        const evt = JSON.parse(line.slice(5).trim());
        onEvent?.(evt);
      } catch {
        // Ignore malformed SSE frame
      }
    }
  }
  return { fallbackRequired: false };
}

export async function streamAIMessage(
  conversationId,
  payload,
  { signal, onMeta, onDelta, onDone, onError }
) {
  const res = await postSseStream(`/ai/conversations/${conversationId}/stream`, payload, {
    signal,
    onEvent: (evt) => {
      if (evt.type === 'meta') onMeta?.(evt);
      else if (evt.type === 'delta') onDelta?.(evt.delta || '');
      else if (evt.type === 'error') onError?.(evt.message || 'AI streaming failed');
      else if (evt.type === 'done') onDone?.(evt);
    },
  });
  if (res?.fallbackRequired) {
    return sendAIMessage(conversationId, payload);
  }
  return null;
}

export async function regenerateAIMessage(conversationId, messageId, payload = {}) {
  const { data } = await apiClient.post(
    `/ai/conversations/${conversationId}/messages/${messageId}/regenerate`,
    payload,
    { timeout: 65000 }
  );
  return data;
}

export async function branchAIConversation(conversationId, messageId) {
  const { data } = await apiClient.post(
    `/ai/conversations/${conversationId}/messages/${messageId}/branch`
  );
  return data;
}

export async function fetchContextFiles(projectId, query = '') {
  const { data } = await apiClient.get(`/ai/context/files/${projectId}`, {
    params: query ? { q: query } : {},
  });
  return data;
}

export async function testAIRedaction(sampleText, customPatterns = null) {
  const { data } = await apiClient.post('/ai/context/redaction-test', {
    sample_text: sampleText,
    custom_patterns: customPatterns,
  });
  return data;
}

export async function fetchProjectIndexStats(projectId) {
  const { data } = await apiClient.get(`/ai/context/index/${projectId}/stats`);
  return data;
}

export async function clearProjectIndex(projectId) {
  const { data } = await apiClient.delete(`/ai/context/index/${projectId}`);
  return data;
}

export async function fetchContextSources() {
  const { data } = await apiClient.get('/ai/context/projects');
  return data;
}

export async function previewAIContext(payload) {
  const { data } = await apiClient.post('/ai/context/preview', payload, { timeout: 15000 });
  return data;
}

export async function fetchAITools() {
  const { data } = await apiClient.get('/ai/tools');
  return data;
}

export async function executeAITool(toolId, argumentsObj = {}, conversationId = null) {
  const { data } = await apiClient.post(`/ai/tools/${encodeURIComponent(toolId)}/execute`, {
    arguments: argumentsObj,
    conversation_id: conversationId,
  });
  return data;
}

export async function proposeAIFileEdit(payload) {
  const { data } = await apiClient.post('/ai/edits/propose', payload);
  return data;
}

export async function fetchAIApprovals(status = null) {
  const { data } = await apiClient.get('/ai/approvals', { params: status ? { status } : {} });
  return data;
}

export async function approveAIAction(approvalId, approvedHunks = null) {
  const body = approvedHunks ? { approved_hunks: approvedHunks } : undefined;
  const { data } = await apiClient.post(`/ai/approvals/${approvalId}/approve`, body);
  return data;
}

export async function fetchAIFileSnapshots(projectId = null) {
  const { data } = await apiClient.get('/ai/edits/snapshots', {
    params: projectId ? { project_id: projectId } : {},
  });
  return data;
}

export async function undoAIFileSnapshot(snapshotId) {
  const { data } = await apiClient.post(`/ai/edits/snapshots/${snapshotId}/undo`);
  return data;
}

export async function rejectAIAction(approvalId) {
  const { data } = await apiClient.post(`/ai/approvals/${approvalId}/reject`);
  return data;
}

export async function fetchAIUsage() {
  const { data } = await apiClient.get('/ai/usage');
  return data;
}

export async function fetchAIUsageHistory(limit = 100) {
  const { data } = await apiClient.get('/ai/usage/history', { params: { limit } });
  return data;
}

// --- Universal AI: Local Engines, Hardware, Tasks, Permissions, Memory, Browser & MCP ---

export async function fetchLocalEngines() {
  const { data } = await apiClient.get('/ai/engines');
  return data;
}

export async function fetchHardwareProfile() {
  const { data } = await apiClient.get('/ai/hardware');
  return data;
}

export async function fetchModelRecommendations() {
  const { data } = await apiClient.get('/ai/models/recommendations');
  return data;
}

export async function fetchAIModelRecords() {
  const { data } = await apiClient.get('/ai/models/records');
  return data;
}

export async function setOllamaModelMemoryState(payload) {
  const { data } = await apiClient.post('/ai/models/memory-state', payload, { timeout: 65000 });
  return data;
}

export async function fetchAITasks() {
  const { data } = await apiClient.get('/ai/tasks');
  return data;
}

export async function createAITask(payload) {
  const { data } = await apiClient.post('/ai/tasks', payload, { timeout: 25000 });
  return data;
}

export async function executeAITask(taskId) {
  const { data } = await apiClient.post(`/ai/tasks/${taskId}/execute`, {}, { timeout: 65000 });
  return data;
}

export async function cancelAITask(taskId) {
  const { data } = await apiClient.post(`/ai/tasks/${taskId}/cancel`);
  return data;
}

export async function updateAITaskStep(taskId, stepId, payload) {
  const { data } = await apiClient.patch(`/ai/tasks/${taskId}/steps/${stepId}`, payload);
  return data;
}

export async function retryAITask(taskId) {
  const { data } = await apiClient.post(`/ai/tasks/${taskId}/retry`, {}, { timeout: 65000 });
  return data;
}

export async function streamAITaskExecution(taskId, { signal, onEvent } = {}) {
  return postSseStream(`/ai/tasks/${taskId}/execute-stream`, {}, { signal, onEvent });
}

export async function exportAITaskToWorkflow(taskId) {
  const { data } = await apiClient.post(`/ai/tasks/${taskId}/export-workflow`);
  return data;
}

export async function pullOllamaModelStream(providerId, modelId, { signal, onEvent } = {}) {
  return postSseStream('/ai/models/ollama/pull', { provider_id: providerId, model_id: modelId }, { signal, onEvent });
}

export async function deleteAIModelRecord(modelRecordId) {
  const { data } = await apiClient.delete(`/ai/models/${modelRecordId}`, { timeout: 25000 });
  return data;
}

export async function benchmarkAIModel(providerId, modelId) {
  const { data } = await apiClient.post('/ai/models/benchmark', { provider_id: providerId, model_id: modelId }, { timeout: 55000 });
  return data;
}

export async function tuneAIModel(payload) {
  const { data } = await apiClient.post('/ai/models/tune', payload);
  return data;
}

export async function fetchAIToolPermissions(projectId = null) {
  const { data } = await apiClient.get('/ai/permissions', {
    params: projectId ? { project_id: projectId } : {},
  });
  return data;
}

export async function updateAIToolPermission(toolId, payload) {
  const { data } = await apiClient.put(`/ai/permissions/${encodeURIComponent(toolId)}`, payload);
  return data;
}

export async function fetchAIToolExecutions(limit = 100) {
  const { data } = await apiClient.get('/ai/executions', { params: { limit } });
  return data;
}

export async function indexProjectContext(projectId) {
  const { data } = await apiClient.post(`/ai/context/index/${projectId}`, {}, { timeout: 30000 });
  return data;
}

export async function searchProjectContext(projectId, q) {
  const { data } = await apiClient.get(`/ai/context/search/${projectId}`, { params: { q } });
  return data;
}

export async function fetchAIMemories(params = {}) {
  const { data } = await apiClient.get('/ai/memory', { params });
  return data;
}

export async function createAIMemory(payload) {
  const { data } = await apiClient.post('/ai/memory', payload);
  return data;
}

export async function updateAIMemory(memoryId, payload) {
  const { data } = await apiClient.patch(`/ai/memory/${memoryId}`, payload);
  return data;
}

export async function deleteAIMemory(memoryId) {
  const { data } = await apiClient.delete(`/ai/memory/${memoryId}`);
  return data;
}

export async function approveProposedMemory(memoryId) {
  const { data } = await apiClient.post(`/ai/memory/${memoryId}/approve`);
  return data;
}

export async function rejectProposedMemory(memoryId) {
  const { data } = await apiClient.post(`/ai/memory/${memoryId}/reject`);
  return data;
}

export async function readProjectRulesFile(projectId) {
  const { data } = await apiClient.get('/ai/memory/rules-file', { params: { project_id: projectId } });
  return data;
}

export async function syncMemoryToRulesFile(projectId, targetFile = '.devstation-rules') {
  const { data } = await apiClient.post('/ai/memory/sync-rules', {
    project_id: projectId,
    target_file: targetFile,
  });
  return data;
}

export async function revokeAllToolAutoApprove() {
  const { data } = await apiClient.post('/ai/permissions/revoke-auto-approve');
  return data;
}

export function getUsageExportUrl(format = 'csv') {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  return `${root}/api/v1/ai/usage/export?format=${encodeURIComponent(format)}`;
}

export async function pruneAIUsage(wipeAll = false) {
  const { data } = await apiClient.post('/ai/usage/prune', { wipe_all: wipeAll });
  return data;
}

export async function fetchBrowserStatus() {
  const { data } = await apiClient.get('/ai/browser/status');
  return data;
}

export async function fetchBrowserPermissions() {
  const { data } = await apiClient.get('/ai/browser/permissions');
  return data;
}

export async function upsertBrowserPermission(payload) {
  const { data } = await apiClient.post('/ai/browser/permissions', payload);
  return data;
}

export async function deleteBrowserPermission(permId) {
  const { data } = await apiClient.delete(`/ai/browser/permissions/${permId}`);
  return data;
}

export async function executeBrowserAction(payload) {
  const { data } = await apiClient.post('/ai/browser/action', payload, { timeout: 30000 });
  return data;
}

export async function fetchBuiltinSoftwareConnectors() {
  const { data } = await apiClient.get('/ai/integrations/software');
  return data;
}

export async function fetchAIIntegrations() {
  const { data } = await apiClient.get('/ai/integrations');
  return data;
}

export async function registerAIIntegration(payload) {
  const { data } = await apiClient.post('/ai/integrations', payload);
  return data;
}

export async function testAIIntegration(integrationId) {
  const { data } = await apiClient.post(`/ai/integrations/${integrationId}/test`, {}, { timeout: 15000 });
  return data;
}

export async function toggleAIIntegration(integrationId, enabled) {
  const { data } = await apiClient.patch(`/ai/integrations/${integrationId}`, { enabled });
  return data;
}

export async function deleteAIIntegration(integrationId) {
  const { data } = await apiClient.delete(`/ai/integrations/${integrationId}`);
  return data;
}

export { normalizeApiError };
