import { apiClient, normalizeApiError } from './apiClient';
import { getAgentRootUrl } from './authSessionStore';

export const monitoringService = {
  async getDashboard() {
    try {
      const { data } = await apiClient.get('/monitoring/dashboard', { timeout: 20000 });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async getHealth() {
    try {
      const { data } = await apiClient.get('/monitoring/health', { timeout: 15000 });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async getSystemMetrics() {
    try {
      const { data } = await apiClient.get('/monitoring/system');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async getSystemHistory(limit = 60) {
    try {
      const { data } = await apiClient.get('/monitoring/system/history', { params: { limit } });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async sampleNow() {
    try {
      const { data } = await apiClient.post('/monitoring/system/sample');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async listProcesses(params = {}) {
    try {
      const { data } = await apiClient.get('/monitoring/processes', { params, timeout: 20000 });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async stopProcess(pid, payload) {
    try {
      const { data } = await apiClient.post(`/monitoring/processes/${pid}/stop`, payload);
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async listServers() {
    try {
      const { data } = await apiClient.get('/monitoring/servers');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async getDockerSummary(includeStats = true) {
    try {
      const { data } = await apiClient.get('/monitoring/docker', {
        params: { include_stats: includeStats },
        timeout: 12000,
      });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async listActivity(params = {}) {
    try {
      const { data } = await apiClient.get('/monitoring/activity', { params, timeout: 10000 });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async listAlerts(params = {}) {
    try {
      const { data } = await apiClient.get('/monitoring/alerts', { params });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async evaluateAlerts() {
    try {
      const { data } = await apiClient.post('/monitoring/alerts/evaluate');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async markAlertRead(id, isRead = true) {
    try {
      const { data } = await apiClient.post(`/monitoring/alerts/${id}/read`, null, {
        params: { is_read: isRead },
      });
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async dismissAlert(id) {
    try {
      const { data } = await apiClient.post(`/monitoring/alerts/${id}/dismiss`);
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async resolveAlert(id) {
    try {
      const { data } = await apiClient.post(`/monitoring/alerts/${id}/resolve`);
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async getPreferences() {
    try {
      const { data } = await apiClient.get('/monitoring/preferences');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async updatePreferences(payload) {
    try {
      const { data } = await apiClient.put('/monitoring/preferences', payload);
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },

  async runRetention() {
    try {
      const { data } = await apiClient.post('/monitoring/retention/run');
      return data;
    } catch (err) {
      throw new Error(normalizeApiError(err), { cause: err });
    }
  },
};

export function healthVariant(status) {
  const s = String(status || '').toLowerCase();
  if (s === 'healthy' || s === 'running' || s === 'passed' || s === 'completed' || s === 'ready') {
    return 'success';
  }
  if (s === 'warning' || s === 'waiting' || s === 'degraded' || s === 'daemon_stopped') {
    return 'warning';
  }
  if (s === 'error' || s === 'critical' || s === 'failed') {
    return 'error';
  }
  return 'default';
}

export function formatBytesPerSecond(bps) {
  const val = Number(bps || 0);
  if (val < 1024) return `${val.toFixed(0)} B/s`;
  if (val < 1024 * 1024) return `${(val / 1024).toFixed(1)} KB/s`;
  return `${(val / (1024 * 1024)).toFixed(2)} MB/s`;
}

export function formatDurationSeconds(sec) {
  const total = Math.max(0, Math.floor(Number(sec || 0)));
  const days = Math.floor(total / 86400);
  const hours = Math.floor((total % 86400) / 3600);
  const mins = Math.floor((total % 3600) / 60);
  if (days > 0) return `${days}d ${hours}h ${mins}m`;
  if (hours > 0) return `${hours}h ${mins}m`;
  return `${mins}m ${total % 60}s`;
}

export function resolveWsMonitoringUrl() {
  const raw = getAgentRootUrl() || 'http://127.0.0.1:8765';
  try {
    const parsed = new URL(raw);
    const proto = parsed.protocol === 'https:' ? 'wss:' : 'ws:';
    return `${proto}//${parsed.host}/ws/v1/events`;
  } catch {
    return 'ws://127.0.0.1:8765/ws/v1/events';
  }
}
