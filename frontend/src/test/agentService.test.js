import { beforeEach, describe, expect, it, vi } from 'vitest';
import { fetchAgentHealth, fetchAgentVersion } from '../services/agentService';
import { apiClient, normalizeApiError } from '../services/apiClient';

describe('agentService and apiClient', () => {
  beforeEach(() => {
    vi.restoreAllMocks();
  });

  it('fetches health payload from /health', async () => {
    const mockData = { status: 'healthy', version: '0.1.0' };
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: mockData });

    const result = await fetchAgentHealth();
    expect(apiClient.get).toHaveBeenCalledWith('/health');
    expect(result).toEqual(mockData);
  });

  it('fetches version payload from /version', async () => {
    const mockData = { name: 'DevStation Agent', version: '0.1.0' };
    vi.spyOn(apiClient, 'get').mockResolvedValueOnce({ data: mockData });

    const result = await fetchAgentVersion();
    expect(apiClient.get).toHaveBeenCalledWith('/version');
    expect(result).toEqual(mockData);
  });

  it('normalizes network and server errors into readable messages', async () => {
    vi.spyOn(apiClient, 'get').mockRejectedValueOnce({ request: {} });
    await expect(fetchAgentHealth()).rejects.toThrow(/127\.0\.0\.1:8765/);

    expect(
      normalizeApiError({
        response: { status: 503, data: { error: { message: 'Database unavailable' } } },
      })
    ).toBe('Database unavailable');
  });
});
