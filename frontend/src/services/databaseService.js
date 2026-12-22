import { apiClient, normalizeApiError } from './apiClient';

export async function fetchDatabaseDrivers() {
  try {
    const response = await apiClient.get('/databases/drivers');
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDatabaseConnections(params = {}) {
  try {
    const response = await apiClient.get('/databases/connections', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDatabaseConnection(connectionId) {
  try {
    const response = await apiClient.get(`/databases/connections/${connectionId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createDatabaseConnection(payload) {
  try {
    const response = await apiClient.post('/databases/connections', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateDatabaseConnection(connectionId, payload) {
  try {
    const response = await apiClient.patch(`/databases/connections/${connectionId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteDatabaseConnection(connectionId) {
  try {
    const response = await apiClient.delete(`/databases/connections/${connectionId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function testDatabaseConnection(payload) {
  try {
    const response = await apiClient.post('/databases/connections/test', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function connectDatabase(connectionId) {
  try {
    const response = await apiClient.post(`/databases/connections/${connectionId}/connect`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function disconnectDatabase(connectionId) {
  try {
    const response = await apiClient.post(`/databases/connections/${connectionId}/disconnect`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDatabaseSchemas(connectionId) {
  try {
    const response = await apiClient.get(`/databases/connections/${connectionId}/schemas`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDatabaseTables(connectionId, params = {}) {
  try {
    const response = await apiClient.get(`/databases/connections/${connectionId}/tables`, {
      params,
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function inspectDatabaseTable(connectionId, tableName, schemaName = null) {
  try {
    const response = await apiClient.get(
      `/databases/connections/${connectionId}/tables/${encodeURIComponent(tableName)}`,
      { params: schemaName ? { schema_name: schemaName } : {} }
    );
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function executeDatabaseQuery(connectionId, payload) {
  try {
    const response = await apiClient.post(
      `/databases/connections/${connectionId}/query`,
      payload,
      { timeout: 125000 }
    );
    return response.data;
  } catch (error) {
    const errObj = error?.response?.data?.error || error?.response?.data?.detail;
    if (error?.response?.status === 409 && errObj && typeof errObj === 'object' && errObj.requires_confirmation) {
      const confirmErr = new Error(errObj.message || 'Destructive SQL confirmation required.', {
        cause: error,
      });
      confirmErr.requiresConfirmation = true;
      confirmErr.primaryVerb = errObj.primary_verb || 'MODIFY';
      throw confirmErr;
    }
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function cancelDatabaseQuery(connectionId) {
  try {
    const response = await apiClient.post(`/databases/connections/${connectionId}/query/cancel`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function formatSqlQuery(queryText) {
  try {
    const response = await apiClient.post('/databases/format-sql', { query_text: queryText });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchDatabaseHistory(connectionId = null, params = {}) {
  try {
    const endpoint = connectionId
      ? `/databases/connections/${connectionId}/history`
      : '/databases/history';
    const response = await apiClient.get(endpoint, { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteDatabaseHistoryEntry(historyId) {
  try {
    const response = await apiClient.delete(`/databases/history/${historyId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function clearDatabaseHistory(connectionId = null) {
  try {
    const response = await apiClient.delete('/databases/history', {
      params: connectionId ? { connection_id: connectionId } : {},
    });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function fetchSavedQueries(params = {}) {
  try {
    const response = await apiClient.get('/databases/saved-queries', { params });
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function createSavedQuery(payload) {
  try {
    const response = await apiClient.post('/databases/saved-queries', payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function updateSavedQuery(queryId, payload) {
  try {
    const response = await apiClient.patch(`/databases/saved-queries/${queryId}`, payload);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}

export async function deleteSavedQuery(queryId) {
  try {
    const response = await apiClient.delete(`/databases/saved-queries/${queryId}`);
    return response.data;
  } catch (error) {
    throw new Error(normalizeApiError(error), { cause: error });
  }
}
