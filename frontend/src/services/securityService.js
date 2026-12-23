import { apiClient, normalizeApiError } from './apiClient';
import { clearPairedWebTokens, setPairedWebTokens, setSessionInfo } from './authSessionStore';

async function call(fn) {
  try {
    return await fn();
  } catch (err) {
    throw new Error(normalizeApiError(err), { cause: err });
  }
}

export const securityService = {
  listScopes: () => call(async () => (await apiClient.get('/security/scopes')).data),
  getSession: () =>
    call(async () => {
      const data = (await apiClient.get('/auth/session')).data;
      setSessionInfo(data);
      return data;
    }),
  initiatePairing: (expiresInSeconds = 180) =>
    call(async () => (await apiClient.post('/pairing/initiate', { expires_in_seconds: expiresInSeconds })).data),
  listPendingPairings: () => call(async () => (await apiClient.get('/pairing/pending')).data),
  approvePairing: (challengeId, approvedScopes) =>
    call(async () => (await apiClient.post(`/pairing/approve/${challengeId}`, { approved_scopes: approvedScopes })).data),
  rejectPairing: (challengeId) =>
    call(async () => (await apiClient.post(`/pairing/reject/${challengeId}`)).data),
  requestWebPairing: (payload) => call(async () => (await apiClient.post('/pairing/request', payload)).data),
  pollPairingStatus: (challengeId, claimSecret) =>
    call(
      async () =>
        (
          await apiClient.get(`/pairing/status/${challengeId}`, {
            headers: { 'X-Pairing-Claim-Secret': claimSecret },
          })
        ).data
    ),
  exchangeWebPairing: (challengeId, claimSecret) =>
    call(async () => {
      const data = (await apiClient.post('/pairing/exchange', { challenge_id: challengeId, claim_secret: claimSecret })).data;
      setPairedWebTokens({
        accessToken: data.access_token,
        csrfToken: data.csrf_token,
        device: data.device,
      });
      return data;
    }),
  logoutPairedSession: () =>
    call(async () => {
      await apiClient.post('/auth/logout');
      clearPairedWebTokens();
      return { logged_out: true };
    }),
  listDevices: () => call(async () => (await apiClient.get('/security/devices')).data),
  updateDeviceScopes: (deviceId, allowedScopes) =>
    call(async () => (await apiClient.put(`/security/devices/${deviceId}/scopes`, { allowed_scopes: allowedScopes })).data),
  revokeDevice: (deviceId) =>
    call(async () => (await apiClient.post(`/security/devices/${deviceId}/revoke`)).data),
  getNetworkSettings: () => call(async () => (await apiClient.get('/security/network')).data),
  updateNetworkSettings: (payload) => call(async () => (await apiClient.put('/security/network', payload)).data),
  listBackups: () => call(async () => (await apiClient.get('/system/backups')).data),
  createBackup: (notes = '') => call(async () => (await apiClient.post('/system/backups', { notes: notes || null }, { timeout: 20000 })).data),
  verifyBackup: (backupId) => call(async () => (await apiClient.get(`/system/backups/${backupId}/verify`)).data),
  restoreBackup: (backupId, confirmRestore = true) =>
    call(async () => (await apiClient.post(`/system/backups/${backupId}/restore`, { confirm_restore: confirmRestore }, { timeout: 25000 })).data),
  checkIntegrity: () => call(async () => (await apiClient.get('/system/integrity')).data),
  getDiagnostics: () => call(async () => (await apiClient.get('/system/diagnostics', { timeout: 10000 })).data),
  checkUpdates: () => call(async () => (await apiClient.get('/system/updates', { timeout: 10000 })).data),
  updateReleaseChannel: (payload) =>
    call(async () => (await apiClient.put('/system/updates/channel', payload)).data),
};
