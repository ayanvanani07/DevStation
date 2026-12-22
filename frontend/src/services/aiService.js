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

export async function streamAIMessage(
  conversationId,
  payload,
  { signal, onMeta, onDelta, onDone, onError }
) {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  const url = `${root}/api/v1/ai/conversations/${conversationId}/stream`;
  const resp = await fetch(url, {
    method: 'POST',
    credentials: 'include',
    signal,
    headers: {
      'Content-Type': 'application/json',
      ...getAuthHeaders(),
    },
    body: JSON.stringify(payload),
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
  if (!resp.body) {
    return sendAIMessage(conversationId, payload);
  }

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
        if (evt.type === 'meta') onMeta?.(evt);
        else if (evt.type === 'delta') onDelta?.(evt.delta || '');
        else if (evt.type === 'error') onError?.(evt.message || 'AI streaming failed');
        else if (evt.type === 'done') onDone?.(evt);
      } catch {
        // Ignore malformed SSE frame
      }
    }
  }
  return null;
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

export async function approveAIAction(approvalId) {
  const { data } = await apiClient.post(`/ai/approvals/${approvalId}/approve`);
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

export { normalizeApiError };
