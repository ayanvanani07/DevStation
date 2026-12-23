import { apiClient, normalizeApiError } from './apiClient';

async function call(fn) {
  try {
    return await fn();
  } catch (err) {
    throw new Error(normalizeApiError(err), { cause: err });
  }
}

export const systemIntelligenceService = {
  getPlatform: () => call(async () => (await apiClient.get('/system/platform')).data),
  getAdapters: () => call(async () => (await apiClient.get('/system/adapters')).data),
  getCapabilities: (params = {}) =>
    call(async () => (await apiClient.get('/system/capabilities', { params })).data),
  getVersionOverview: () => call(async () => (await apiClient.get('/system/version')).data),
  getCompatibility: (params = {}) =>
    call(async () => (await apiClient.get('/system/compatibility', { params })).data),
  getUpdateStatus: () => call(async () => (await apiClient.get('/system/updates')).data),
  getUpdatePreferences: () =>
    call(async () => (await apiClient.get('/system/updates/preferences')).data),
  updateReleaseChannel: (payload) =>
    call(async () => (await apiClient.put('/system/updates/channel', payload)).data),
  getReleaseNotes: () => call(async () => (await apiClient.get('/system/release-notes')).data),
};
