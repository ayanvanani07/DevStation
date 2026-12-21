import { useCallback, useEffect, useState } from 'react';
import {
  fetchEnvironmentOverview,
  fetchEnvironmentTool,
  fetchNodeVersions,
  fetchPythonInterpreters,
  triggerEnvironmentScan,
} from '../services/environmentService';

async function loadAllEnvironmentData(forceScan = false) {
  const [overview, pythonData, nodeData] = await Promise.all([
    forceScan ? triggerEnvironmentScan() : fetchEnvironmentOverview(),
    fetchPythonInterpreters(),
    fetchNodeVersions(),
  ]);
  return { overview, pythonData, nodeData };
}

export function useEnvironment() {
  const [overview, setOverview] = useState(null);
  const [pythonDetails, setPythonDetails] = useState(null);
  const [nodeDetails, setNodeDetails] = useState(null);
  const [loading, setLoading] = useState(true);
  const [scanning, setScanning] = useState(false);
  const [refreshingToolId, setRefreshingToolId] = useState(null);
  const [error, setError] = useState(null);

  useEffect(() => {
    let active = true;
    loadAllEnvironmentData(false)
      .then(({ overview: ov, pythonData, nodeData }) => {
        if (!active) return;
        setOverview(ov);
        setPythonDetails(pythonData);
        setNodeDetails(nodeData);
        setError(null);
        setLoading(false);
      })
      .catch((err) => {
        if (!active) return;
        setError(err instanceof Error ? err.message : 'Unable to scan development environment.');
        setLoading(false);
      });
    return () => {
      active = false;
    };
  }, []);

  const scan = useCallback(async () => {
    setScanning(true);
    setError(null);
    try {
      const { overview: ov, pythonData, nodeData } = await loadAllEnvironmentData(true);
      setOverview(ov);
      setPythonDetails(pythonData);
      setNodeDetails(nodeData);
    } catch (err) {
      setError(err instanceof Error ? err.message : 'Environment scan failed.');
    } finally {
      setScanning(false);
      setLoading(false);
    }
  }, []);

  const refreshTool = useCallback(async (toolId) => {
    setRefreshingToolId(toolId);
    try {
      const updated = await fetchEnvironmentTool(toolId, true);
      setOverview((prev) => {
        if (!prev) return prev;
        const tools = prev.tools.map((t) => (t.tool_id === toolId ? updated : t));
        return { ...prev, tools };
      });
      return updated;
    } finally {
      setRefreshingToolId(null);
    }
  }, []);

  return {
    overview,
    pythonDetails,
    nodeDetails,
    loading,
    scanning,
    refreshingToolId,
    error,
    scan,
    refreshTool,
  };
}
