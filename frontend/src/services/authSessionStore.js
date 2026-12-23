// In-memory session store for desktop tokens and paired browser JWTs (never stores long-lived secrets in localStorage).

const DEFAULT_AGENT_URL = 'http://127.0.0.1:8765';
const WEB_AGENT_URL_KEY = 'devstation_web_agent_url';
const WEB_DEVICE_ID_KEY = 'devstation_web_device_id';
const WEB_DEVICE_NAME_KEY = 'devstation_web_device_name';

const state = {
  agentUrl: '',
  desktopToken: null,
  accessToken: null,
  csrfToken: null,
  sessionInfo: null,
  listeners: new Set(),
};

function loadInitialUrl() {
  const envUrl = import.meta?.env?.VITE_AGENT_API_URL;
  if (typeof window !== 'undefined' && !window.devstationDesktop?.isDesktop) {
    try {
      const saved = window.localStorage.getItem(WEB_AGENT_URL_KEY);
      if (saved) return saved.replace(/\/+$/, '');
    } catch {
      // Ignore storage failures
    }
  }
  return (envUrl || DEFAULT_AGENT_URL).replace(/\/+$/, '');
}

state.agentUrl = loadInitialUrl();

function notify() {
  state.listeners.forEach((fn) => {
    try {
      fn(getAuthSnapshot());
    } catch {
      // Ignore listener errors
    }
  });
}

export function isDesktopClient() {
  if (typeof window !== 'undefined' && window.devstationDesktop?.isDesktop) {
    return true;
  }
  return false;
}

export function isLocalBrowserHost() {
  if (typeof window === 'undefined') return true;
  const host = (window.location?.hostname || '').toLowerCase();
  return !host || host === 'localhost' || host === '127.0.0.1' || host === '::1';
}

export function isWebAgentConfigured() {
  if (isDesktopClient()) return true;
  if (import.meta?.env?.VITE_AGENT_API_URL) return true;
  if (typeof window !== 'undefined') {
    try {
      if (window.localStorage.getItem(WEB_AGENT_URL_KEY)) return true;
    } catch {
      // Ignore storage failures
    }
  }
  return isLocalBrowserHost();
}

export function getAgentRootUrl() {
  return state.agentUrl || DEFAULT_AGENT_URL;
}

export function setDesktopAgentUrl(url) {
  const clean = String(url || '').trim().replace(/\/+$/, '');
  if (clean) {
    state.agentUrl = clean;
    notify();
  }
}

export function setWebAgentRootUrl(url) {
  const clean = String(url || DEFAULT_AGENT_URL).trim().replace(/\/+$/, '');
  state.agentUrl = clean;
  if (typeof window !== 'undefined' && !isDesktopClient()) {
    try {
      window.localStorage.setItem(WEB_AGENT_URL_KEY, clean);
    } catch {
      // Ignore
    }
  }
  notify();
}

export function getOrCreateWebDeviceIdentity() {
  if (typeof window === 'undefined') {
    return { deviceId: 'web-client', deviceName: 'Web Browser' };
  }
  let deviceId = '';
  let deviceName = '';
  try {
    deviceId = window.localStorage.getItem(WEB_DEVICE_ID_KEY) || '';
    deviceName = window.localStorage.getItem(WEB_DEVICE_NAME_KEY) || '';
  } catch {
    // Ignore storage access errors
  }
  if (!deviceId) {
    const rand =
      typeof crypto !== 'undefined' && crypto.randomUUID
        ? crypto.randomUUID()
        : `web-${Math.random().toString(36).slice(2, 12)}`;
    deviceId = `browser-${rand}`;
    try {
      window.localStorage.setItem(WEB_DEVICE_ID_KEY, deviceId);
    } catch {
      // Ignore
    }
  }
  if (!deviceName) {
    const ua = navigator?.userAgent || '';
    const browserLabel = ua.includes('Edg/')
      ? 'Microsoft Edge Browser'
      : ua.includes('Chrome/')
        ? 'Chrome Browser'
        : ua.includes('Firefox/')
          ? 'Firefox Browser'
          : 'Web Browser';
    deviceName = `${browserLabel} (${window.location.host || 'local'})`;
  }
  return { deviceId, deviceName };
}

export function setDesktopToken(token) {
  state.desktopToken = token || null;
  notify();
}

export function setPairedWebTokens({ accessToken, csrfToken, device }) {
  state.accessToken = accessToken || null;
  state.csrfToken = csrfToken || null;
  if (device) {
    state.sessionInfo = {
      authenticated: true,
      kind: 'paired_web',
      device_id: device.device_id,
      device_name: device.device_name,
      is_desktop: false,
      client_context: 'remote_web',
      scopes: device.allowed_scopes || [],
    };
  }
  notify();
}

export function setSessionInfo(info) {
  state.sessionInfo = info || null;
  notify();
}

export function clearPairedWebTokens() {
  state.accessToken = null;
  state.csrfToken = null;
  state.sessionInfo = null;
  notify();
}

export function getAuthHeaders() {
  const headers = {
    'X-DevStation-Client': isDesktopClient() ? 'desktop' : 'web',
  };
  if (state.desktopToken && isDesktopClient()) {
    headers['X-DevStation-Desktop-Token'] = state.desktopToken;
  } else if (state.accessToken) {
    headers.Authorization = `Bearer ${state.accessToken}`;
  }
  if (state.csrfToken) {
    headers['X-CSRF-Token'] = state.csrfToken;
  }
  return headers;
}

export function getWsAuthToken() {
  return state.accessToken || state.desktopToken || null;
}

export function getAuthSnapshot() {
  return {
    isDesktop: isDesktopClient(),
    agentUrl: getAgentRootUrl(),
    hasDesktopToken: Boolean(state.desktopToken),
    hasPairedToken: Boolean(state.accessToken),
    sessionInfo: state.sessionInfo,
  };
}

export function subscribeAuth(listener) {
  state.listeners.add(listener);
  return () => state.listeners.delete(listener);
}

export function readCookie(name) {
  if (typeof document === 'undefined') return null;
  const match = document.cookie
    .split(';')
    .map((c) => c.trim())
    .find((c) => c.startsWith(`${name}=`));
  return match ? decodeURIComponent(match.slice(name.length + 1)) : null;
}
