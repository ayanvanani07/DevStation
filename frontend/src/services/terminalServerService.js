import { apiClient } from './apiClient';
import { getAgentRootUrl, getWsAuthToken } from './authSessionStore';

// --- Terminal Workspace ---

export async function fetchTerminalWorkspace() {
  const { data } = await apiClient.get('/terminal', { timeout: 20000 });
  return data;
}

export async function fetchShells() {
  const { data } = await apiClient.get('/terminal/shells', { timeout: 20000 });
  return data;
}

export async function fetchTerminalSessions(includeClosed = false) {
  const { data } = await apiClient.get('/terminal/sessions', {
    params: { include_closed: includeClosed },
    timeout: 15000,
  });
  return data;
}

export async function createTerminalSession(payload) {
  const { data } = await apiClient.post('/terminal/sessions', payload, { timeout: 25000 });
  return data;
}

export async function updateTerminalSession(sessionUid, payload) {
  const { data } = await apiClient.patch(`/terminal/sessions/${sessionUid}`, payload);
  return data;
}

export async function reorderTerminalLayout(items) {
  const { data } = await apiClient.post('/terminal/sessions/reorder', { items });
  return data;
}

export async function resizeTerminalSession(sessionUid, cols, rows) {
  const { data } = await apiClient.post(`/terminal/sessions/${sessionUid}/resize`, { cols, rows });
  return data;
}

export async function sendTerminalInput(sessionUid, inputData) {
  const { data } = await apiClient.post(`/terminal/sessions/${sessionUid}/input`, { data: inputData });
  return data;
}

export async function executeTerminalCommand(sessionUid, command, appendNewline = true) {
  const { data } = await apiClient.post(`/terminal/sessions/${sessionUid}/execute`, {
    command,
    append_newline: appendNewline,
  });
  return data;
}

export async function interruptTerminalSession(sessionUid) {
  const { data } = await apiClient.post(`/terminal/sessions/${sessionUid}/interrupt`);
  return data;
}

export async function closeTerminalSession(sessionUid) {
  const { data } = await apiClient.delete(`/terminal/sessions/${sessionUid}`);
  return data;
}

export async function fetchCommandHistory(params = {}) {
  const { data } = await apiClient.get('/terminal/history', { params });
  return data;
}

export async function clearCommandHistory(projectId = null) {
  const { data } = await apiClient.delete('/terminal/history', {
    params: projectId ? { project_id: projectId } : {},
  });
  return data;
}

export async function fetchTerminalProfiles() {
  const { data } = await apiClient.get('/terminal/profiles');
  return data;
}

export async function createTerminalProfile(payload) {
  const { data } = await apiClient.post('/terminal/profiles', payload);
  return data;
}

export async function updateTerminalProfile(profileId, payload) {
  const { data } = await apiClient.patch(`/terminal/profiles/${profileId}`, payload);
  return data;
}

export async function deleteTerminalProfile(profileId) {
  const { data } = await apiClient.delete(`/terminal/profiles/${profileId}`);
  return data;
}

export async function fetchCommandPresets(technology = null) {
  const { data } = await apiClient.get('/terminal/presets', {
    params: technology ? { technology } : {},
  });
  return data;
}

export async function createCommandPreset(payload) {
  const { data } = await apiClient.post('/terminal/presets', payload);
  return data;
}

export async function deleteCommandPreset(presetId) {
  const { data } = await apiClient.delete(`/terminal/presets/${presetId}`);
  return data;
}

export function buildTerminalWebSocketUrl(sessionUid) {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  const wsRoot = root.replace(/^http:/i, 'ws:').replace(/^https:/i, 'wss:');
  return `${wsRoot}/ws/v1/terminal/${encodeURIComponent(sessionUid)}`;
}

export function openTerminalWebSocket(sessionUid, { onOutput, onReady, onExit, onError, onClose }) {
  if (typeof WebSocket === 'undefined') {
    return null;
  }
  const ws = new WebSocket(buildTerminalWebSocketUrl(sessionUid));
  ws.onmessage = (event) => {
    try {
      const msg = JSON.parse(event.data);
      if (msg.type === 'auth.required') {
        const token = getWsAuthToken();
        if (token) {
          ws.send(JSON.stringify({ type: 'auth', token }));
        }
      } else if (msg.type === 'terminal.ready') {
        onReady?.(msg);
      } else if (msg.type === 'output') {
        onOutput?.(msg.data || '');
      } else if (msg.type === 'exit') {
        onExit?.(msg);
      } else if (msg.type === 'error') {
        onError?.(msg.message || 'Terminal WebSocket error');
      }
    } catch {
      // Ignore malformed frames
    }
  };
  ws.onerror = () => {
    onError?.('WebSocket connection failed');
  };
  ws.onclose = () => {
    onClose?.();
  };
  return ws;
}

// --- Local Servers & Groups ---

export async function fetchLocalServers(params = {}) {
  const { data } = await apiClient.get('/servers', { params, timeout: 15000 });
  return data;
}

export async function fetchLocalServer(serverId) {
  const { data } = await apiClient.get(`/servers/${serverId}`, { timeout: 15000 });
  return data;
}

export async function discoverLocalServers(projectId = null) {
  const { data } = await apiClient.get('/servers/discover', {
    params: projectId ? { project_id: projectId } : {},
    timeout: 20000,
  });
  return data;
}

export async function createLocalServer(payload) {
  const { data } = await apiClient.post('/servers', payload);
  return data;
}

export async function updateLocalServer(serverId, payload) {
  const { data } = await apiClient.patch(`/servers/${serverId}`, payload);
  return data;
}

export async function deleteLocalServer(serverId) {
  const { data } = await apiClient.delete(`/servers/${serverId}`);
  return data;
}

export async function startLocalServer(serverId, overridePort = null) {
  const body = overridePort ? { override_port: overridePort } : {};
  const { data } = await apiClient.post(`/servers/${serverId}/start`, body, { timeout: 25000 });
  return data;
}

export async function stopLocalServer(serverId, force = false) {
  const { data } = await apiClient.post(`/servers/${serverId}/stop`, { force }, { timeout: 20000 });
  return data;
}

export async function restartLocalServer(serverId, overridePort = null) {
  const body = overridePort ? { override_port: overridePort } : {};
  const { data } = await apiClient.post(`/servers/${serverId}/restart`, body, { timeout: 25000 });
  return data;
}

export async function triggerServerHealthCheck(serverId) {
  const { data } = await apiClient.post(`/servers/${serverId}/health-check`);
  return data;
}

export async function fetchServerLogs(serverId, params = {}) {
  const { data } = await apiClient.get(`/servers/${serverId}/logs`, { params });
  return data;
}

export function getServerLogExportUrl(serverId) {
  const root = getAgentRootUrl().replace(/\/+$/, '');
  return `${root}/api/v1/servers/${serverId}/logs/export`;
}

export async function fetchServerGroups() {
  const { data } = await apiClient.get('/server-groups');
  return data;
}

export async function createServerGroup(payload) {
  const { data } = await apiClient.post('/server-groups', payload);
  return data;
}

export async function updateServerGroup(groupId, payload) {
  const { data } = await apiClient.patch(`/server-groups/${groupId}`, payload);
  return data;
}

export async function deleteServerGroup(groupId) {
  const { data } = await apiClient.delete(`/server-groups/${groupId}`);
  return data;
}

export async function startServerGroup(groupId) {
  const { data } = await apiClient.post(`/server-groups/${groupId}/start`, {}, { timeout: 30000 });
  return data;
}

export async function stopServerGroup(groupId) {
  const { data } = await apiClient.post(`/server-groups/${groupId}/stop`, {}, { timeout: 15000 });
  return data;
}

// --- Ports & Processes ---

export async function fetchListeningPorts(params = {}) {
  const { data } = await apiClient.get('/ports', { params, timeout: 15000 });
  return data;
}

export async function checkPortConflict(port, host = '127.0.0.1') {
  const { data } = await apiClient.get(`/ports/${port}/check`, { params: { host }, timeout: 15000 });
  return data;
}

export async function fetchProcesses(params = {}) {
  const { data } = await apiClient.get('/processes', { params, timeout: 20000 });
  return data;
}

export async function stopOwnedProcess(pid, force = false, reason = 'Stopped by user') {
  const { data } = await apiClient.post(`/processes/${pid}/stop`, {
    confirm: true,
    force,
    reason,
  });
  return data;
}
