import { useCallback, useEffect, useState } from 'react';
import { APP_VERSION, EXPECTED_API_VERSION } from '../constants/version';
import { fetchAgentCompatibility, fetchAgentHealth, fetchAgentVersion } from '../services/agentService';
import {
  getAuthSnapshot,
  isDesktopClient,
  isWebAgentConfigured,
  setDesktopAgentUrl,
  setDesktopToken,
  setSessionInfo,
} from '../services/authSessionStore';
import { securityService } from '../services/securityService';
import { getLiveConnectionState, subscribeLiveEvents } from './useLiveEvents';

const EXPECTED_APP_VERSION = APP_VERSION;

async function loadAgentSnapshot() {
  let desktopInfo = null;
  let desktopAgentState = null;

  if (typeof window !== 'undefined' && window.devstationDesktop) {
    try {
      const authCtx = window.devstationDesktop.getAuthContext
        ? await window.devstationDesktop.getAuthContext()
        : null;
      if (authCtx?.token) {
        setDesktopToken(authCtx.token);
      }
      [desktopInfo, desktopAgentState] = await Promise.all([
        window.devstationDesktop.getAppInfo(),
        window.devstationDesktop.getAgentStatus(),
      ]);
      const resolvedUrl = desktopAgentState?.url || desktopInfo?.agentUrl;
      if (resolvedUrl) {
        setDesktopAgentUrl(resolvedUrl);
      }
    } catch {
      // Desktop metadata probe is non-fatal.
    }
  }

  if (!isDesktopClient() && !isWebAgentConfigured()) {
    throw new Error(
      'No paired DevStation Agent endpoint configured yet. Open Settings -> Web Pairing to enter your Desktop agent URL and pairing code.'
    );
  }

  const [healthData, versionData] = await Promise.all([
    fetchAgentHealth(),
    fetchAgentVersion(),
  ]);

  let sessionInfo;
  try {
    sessionInfo = await securityService.getSession();
    setSessionInfo(sessionInfo);
  } catch {
    sessionInfo = getAuthSnapshot().sessionInfo;
  }

  let compatibility = null;
  if (typeof fetchAgentCompatibility === 'function') {
    try {
      compatibility = await fetchAgentCompatibility({
        client_version: desktopInfo?.version || EXPECTED_APP_VERSION,
        client_type: isDesktopClient() ? 'desktop' : 'web',
        client_platform: desktopInfo?.platform || undefined,
        expected_api_version: EXPECTED_API_VERSION,
      });
    } catch {
      compatibility = null;
    }
  }

  return { healthData, versionData, desktopInfo, desktopAgentState, sessionInfo, compatibility };
}

export function useAgentStatus() {
  const [status, setStatus] = useState('loading'); // 'loading' | 'connected' | 'error'
  const [health, setHealth] = useState(null);
  const [version, setVersion] = useState(null);
  const [error, setError] = useState(null);
  const [lastChecked, setLastChecked] = useState(null);
  const [desktopInfo, setDesktopInfo] = useState(null);
  const [desktopAgentState, setDesktopAgentState] = useState(null);
  const [sessionInfo, setLocalSessionInfo] = useState(null);
  const [compatibility, setCompatibility] = useState(null);
  const [restarting, setRestarting] = useState(false);
  const [liveConnected, setLiveConnected] = useState(getLiveConnectionState);
  const [liveMetrics, setLiveMetrics] = useState(null);

  const applySnapshot = useCallback((snapshot) => {
    setHealth(snapshot.healthData);
    setVersion(snapshot.versionData);
    if (snapshot.desktopInfo !== null) {
      setDesktopInfo(snapshot.desktopInfo);
    }
    if (snapshot.desktopAgentState !== null) {
      setDesktopAgentState(snapshot.desktopAgentState);
    }
    setLocalSessionInfo(snapshot.sessionInfo || null);
    setCompatibility(snapshot.compatibility || null);
    setError(null);
    setStatus('connected');
    setLastChecked(new Date().toISOString());
  }, []);

  const applyFailure = useCallback(async (err) => {
    setHealth(null);
    setVersion(null);
    setLocalSessionInfo(null);
    setCompatibility(null);
    setError(err instanceof Error ? err.message : 'Failed to connect to local agent.');
    setStatus('error');
    setLastChecked(new Date().toISOString());

    if (typeof window !== 'undefined' && window.devstationDesktop) {
      try {
        const [appInfo, agentState] = await Promise.all([
          window.devstationDesktop.getAppInfo(),
          window.devstationDesktop.getAgentStatus(),
        ]);
        setDesktopInfo(appInfo);
        setDesktopAgentState(agentState);
      } catch {
        // Desktop metadata probe is non-fatal.
      }
    }
  }, []);

  const checkConnection = useCallback(async () => {
    setStatus('loading');
    setError(null);
    try {
      const snapshot = await loadAgentSnapshot();
      applySnapshot(snapshot);
    } catch (err) {
      await applyFailure(err);
    }
  }, [applyFailure, applySnapshot]);

  const restartDesktopAgent = useCallback(async () => {
    if (typeof window === 'undefined' || !window.devstationDesktop?.restartAgent) {
      return;
    }
    setRestarting(true);
    try {
      await window.devstationDesktop.restartAgent();
    } finally {
      setRestarting(false);
      await checkConnection();
    }
  }, [checkConnection]);

  useEffect(() => {
    let active = true;

    loadAgentSnapshot()
      .then((snapshot) => {
        if (active) {
          applySnapshot(snapshot);
        }
      })
      .catch(async (err) => {
        if (active) {
          await applyFailure(err);
        }
      });

    // Quiet live WebSocket telemetry updates without resetting loading state
    const unsubscribe = subscribeLiveEvents(
      (msg) => {
        if (!active || !msg) return;
        if (msg.type === 'monitoring.metrics' && msg.payload) {
          const p = msg.payload;
          setLiveMetrics(p);
          setLastChecked(p.captured_at || new Date().toISOString());
          setHealth((prev) => {
            if (!prev) return prev;
            return {
              ...prev,
              system: {
                ...prev.system,
                cpu_percent: p.cpu_percent ?? prev.system?.cpu_percent,
                memory_percent: p.memory_percent ?? prev.system?.memory_percent,
                memory_used_mb: p.memory_used_mb ?? prev.system?.memory_used_mb,
                memory_total_mb: p.memory_total_mb ?? prev.system?.memory_total_mb,
                disk_percent: p.disk_percent ?? prev.system?.disk_percent,
              },
            };
          });
        }
      },
      (isLive) => {
        if (active) setLiveConnected(isLive);
      }
    );

    // Gentle quiet background health sync every 15s (never flashes loading skeleton)
    const timer = window.setInterval(() => {
      if (typeof document !== 'undefined' && document.hidden) return;
      fetchAgentHealth()
        .then((nextHealth) => {
          if (!active) return;
          setHealth(nextHealth);
          setError(null);
          setStatus('connected');
          setLastChecked(new Date().toISOString());
        })
        .catch(() => {
          // Keep last known snapshot until explicit reconnect or next tick
        });
    }, 15000);

    return () => {
      active = false;
      unsubscribe();
      window.clearInterval(timer);
    };
  }, [applyFailure, applySnapshot]);

  const versionMismatch =
    (compatibility && compatibility.severity === 'incompatible') ||
    (compatibility && compatibility.severity === 'warn') ||
    (Boolean(version?.version) && version.version !== EXPECTED_APP_VERSION);

  return {
    status,
    health,
    version,
    compatibility,
    error,
    lastChecked,
    desktopInfo,
    desktopAgentState,
    sessionInfo,
    liveConnected,
    liveMetrics,
    isDesktop: isDesktopClient(),
    versionMismatch,
    restarting,
    retry: checkConnection,
    restartDesktopAgent,
  };
}
