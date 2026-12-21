import { useCallback, useEffect, useState } from 'react';
import { fetchAgentHealth, fetchAgentVersion } from '../services/agentService';

async function loadAgentSnapshot() {
  const [healthData, versionData] = await Promise.all([
    fetchAgentHealth(),
    fetchAgentVersion(),
  ]);

  let desktopInfo = null;
  let desktopAgentState = null;

  if (typeof window !== 'undefined' && window.devstationDesktop) {
    try {
      [desktopInfo, desktopAgentState] = await Promise.all([
        window.devstationDesktop.getAppInfo(),
        window.devstationDesktop.getAgentStatus(),
      ]);
    } catch {
      // Desktop metadata probe is non-fatal.
    }
  }

  return { healthData, versionData, desktopInfo, desktopAgentState };
}

export function useAgentStatus() {
  const [status, setStatus] = useState('loading'); // 'loading' | 'connected' | 'error'
  const [health, setHealth] = useState(null);
  const [version, setVersion] = useState(null);
  const [error, setError] = useState(null);
  const [lastChecked, setLastChecked] = useState(null);
  const [desktopInfo, setDesktopInfo] = useState(null);
  const [desktopAgentState, setDesktopAgentState] = useState(null);
  const [restarting, setRestarting] = useState(false);

  const applySnapshot = useCallback((snapshot) => {
    setHealth(snapshot.healthData);
    setVersion(snapshot.versionData);
    if (snapshot.desktopInfo !== null) {
      setDesktopInfo(snapshot.desktopInfo);
    }
    if (snapshot.desktopAgentState !== null) {
      setDesktopAgentState(snapshot.desktopAgentState);
    }
    setError(null);
    setStatus('connected');
    setLastChecked(new Date().toISOString());
  }, []);

  const applyFailure = useCallback(async (err) => {
    setHealth(null);
    setVersion(null);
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

    return () => {
      active = false;
    };
  }, [applyFailure, applySnapshot]);

  return {
    status,
    health,
    version,
    error,
    lastChecked,
    desktopInfo,
    desktopAgentState,
    restarting,
    retry: checkConnection,
    restartDesktopAgent,
  };
}
