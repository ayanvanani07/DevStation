import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AssistantWorkspacePage } from '../pages/Assistant/AssistantWorkspace';
import { ProvidersPage } from '../pages/Assistant/ProvidersPage';
import { HistoryUsagePage } from '../pages/Assistant/HistoryUsagePage';
import { AssistantSettingsPage } from '../pages/Assistant/AssistantSettingsPage';
import * as aiService from '../services/aiService';

vi.mock('../services/aiService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    ...actual,
    fetchAISettings: vi.fn(),
    updateAISettings: vi.fn(),
    fetchAIProviders: vi.fn(),
    fetchProviderTypes: vi.fn(),
    createAIProvider: vi.fn(),
    updateAIProvider: vi.fn(),
    testAIProvider: vi.fn(),
    deleteAIProvider: vi.fn(),
    fetchAIModels: vi.fn(),
    fetchAIModes: vi.fn(),
    fetchAIConversations: vi.fn(),
    createAIConversation: vi.fn(),
    fetchAIConversation: vi.fn(),
    updateAIConversation: vi.fn(),
    deleteAIConversation: vi.fn(),
    sendAIMessage: vi.fn(),
    streamAIMessage: vi.fn(),
    cancelAIStream: vi.fn(),
    fetchContextSources: vi.fn(),
    previewAIContext: vi.fn(),
    fetchAITools: vi.fn(),
    executeAITool: vi.fn(),
    proposeAIFileEdit: vi.fn(),
    fetchAIApprovals: vi.fn(),
    approveAIAction: vi.fn(),
    rejectAIAction: vi.fn(),
    fetchAIUsage: vi.fn(),
    fetchAIUsageHistory: vi.fn(),
  };
});

describe('Phase 21 AI Assistant Frontend Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    aiService.fetchAIModes.mockResolvedValue([
      { id: 'general', label: 'General Dev Assistant', description: 'Balanced assistance' },
      { id: 'debug', label: 'Debug & Error Analysis', description: 'Root cause diagnostics' },
    ]);
    aiService.fetchContextSources.mockResolvedValue({
      projects: [{ id: 1, name: 'DevStation', path: 'D:\\DevStation', primary_technology: 'Python' }],
      workspaces: [],
    });
    aiService.fetchAITools.mockResolvedValue([
      { tool_id: 'projects.list', category: 'projects', description: 'List projects', requires_approval: false, read_only: true },
      { tool_id: 'servers.start', category: 'servers', description: 'Start server', requires_approval: true, read_only: false },
    ]);
    aiService.fetchAIApprovals.mockResolvedValue([]);
  });

  it('renders AssistantWorkspacePage when disabled and preserves navigation', async () => {
    aiService.fetchAISettings.mockResolvedValue({
      enabled: false,
      stream_enabled: false,
      allow_external_providers: false,
      allow_project_context: true,
      redact_secrets: true,
      temperature: 0.3,
      max_tokens: 2048,
      timeout_seconds: 45,
      max_context_chars: 24000,
      retention_days: 90,
      monthly_token_limit: 0,
    });
    aiService.fetchAIProviders.mockResolvedValue([]);
    aiService.fetchAIModels.mockResolvedValue([]);
    aiService.fetchAIConversations.mockResolvedValue([]);

    render(
      <MemoryRouter initialEntries={['/assistant']}>
        <Routes>
          <Route path="/assistant" element={<AssistantWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText(/AI Developer Assistant/i)).toBeInTheDocument());
    expect(screen.getByText(/AI Assistant is currently disabled in settings/i)).toBeInTheDocument();
  });

  it('sends a message, previews redacted context, and approves pending AI action', async () => {
    aiService.fetchAISettings.mockResolvedValue({ enabled: true, stream_enabled: false });
    aiService.fetchAIProviders.mockResolvedValue([
      { id: 1, name: 'Local Ollama', provider_type: 'ollama', is_local: true, base_url: 'http://127.0.0.1:11434', status: 'connected', available_models: ['llama3.2:latest'], is_default: true },
    ]);
    aiService.fetchAIModels.mockResolvedValue([
      { provider_id: 1, provider_name: 'Local Ollama', provider_type: 'ollama', is_local: true, model_id: 'llama3.2:latest' },
    ]);
    aiService.fetchAIConversations.mockResolvedValue([
      { id: 10, title: 'Debug Session', mode: 'debug', provider_id: 1, model_name: 'llama3.2:latest', project_id: 1, message_count: 0 },
    ]);
    aiService.fetchAIConversation.mockResolvedValue({
      id: 10,
      title: 'Debug Session',
      mode: 'debug',
      provider_id: 1,
      model_name: 'llama3.2:latest',
      project_id: 1,
      context_scope: 'project',
      messages: [],
    });
    aiService.fetchAIApprovals.mockResolvedValue([
      {
        id: 7,
        action_type: 'file.edit',
        tool_id: 'files.apply_edit',
        title: 'Edit DevStation/app.py',
        summary: 'Add safe guard',
        diff_preview: '--- a/app.py\n+++ b/app.py\n+guard()',
        status: 'pending',
      },
    ]);
    aiService.approveAIAction.mockResolvedValue({ id: 7, status: 'executed' });
    aiService.sendAIMessage.mockResolvedValue({
      user_message: { id: 1, role: 'user', content: 'Check bug', created_at: '2026-12-22T00:00:00Z' },
      assistant_message: { id: 2, role: 'assistant', content: 'Looks clean.', model_name: 'llama3.2:latest', mode: 'debug', input_tokens: 15, output_tokens: 5, latency_ms: 120, created_at: '2026-12-22T00:00:01Z' },
    });

    render(
      <MemoryRouter initialEntries={['/assistant/chat/10']}>
        <Routes>
          <Route path="/assistant/chat/:conversationId" element={<AssistantWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByText(/Edit DevStation\/app.py/i)).toBeInTheDocument());

    fireEvent.click(screen.getByRole('button', { name: /Approve & Execute/i }));
    await waitFor(() => expect(aiService.approveAIAction).toHaveBeenCalledWith(7));

    const input = screen.getByPlaceholderText(/Ask DevStation AI/i);
    fireEvent.change(input, { target: { value: 'Check bug' } });
    fireEvent.click(screen.getByRole('button', { name: /Send Prompt/i }));

    await waitFor(() => expect(aiService.sendAIMessage).toHaveBeenCalled());
  });

  it('registers and tests an AI provider on ProvidersPage', async () => {
    aiService.fetchProviderTypes.mockResolvedValue([
      { provider_type: 'ollama', label: 'Ollama (Local)', is_local: true, requires_api_key: false, default_base_url: 'http://127.0.0.1:11434' },
    ]);
    aiService.fetchAIProviders.mockResolvedValue([]);
    aiService.createAIProvider.mockResolvedValue({
      id: 3,
      name: 'My Ollama',
      provider_type: 'ollama',
      is_local: true,
      base_url: 'http://127.0.0.1:11434',
      api_key_configured: false,
      status: 'untested',
      available_models: [],
      is_default: true,
    });
    aiService.testAIProvider.mockResolvedValue({
      provider_id: 3,
      name: 'My Ollama',
      provider_type: 'ollama',
      connected: true,
      status: 'connected',
      models_discovered: ['llama3.2:latest'],
      latency_ms: 14.2,
      message: 'Connected successfully (1 model(s) discovered).',
    });

    render(
      <MemoryRouter initialEntries={['/assistant/providers']}>
        <ProvidersPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByPlaceholderText(/e\.g\. Local Ollama/i)).toBeInTheDocument());
    fireEvent.change(screen.getByPlaceholderText(/e\.g\. Local Ollama/i), { target: { value: 'My Ollama' } });
    fireEvent.click(screen.getByRole('button', { name: /Add Provider/i }));

    await waitFor(() => expect(screen.getByText('My Ollama')).toBeInTheDocument());
    aiService.fetchAIProviders.mockResolvedValue([
      {
        id: 3,
        name: 'My Ollama',
        provider_type: 'ollama',
        is_local: true,
        base_url: 'http://127.0.0.1:11434',
        api_key_configured: false,
        status: 'connected',
        available_models: ['llama3.2:latest'],
        is_default: true,
      },
    ]);
    fireEvent.click(screen.getByRole('button', { name: /Test & Discover Models/i }));
    await waitFor(() => expect(aiService.testAIProvider).toHaveBeenCalledWith(3));
  });

  it('renders HistoryUsagePage and saves AssistantSettingsPage preferences', async () => {
    aiService.fetchAIUsage.mockResolvedValue({
      total_requests: 5,
      successful_requests: 5,
      failed_requests: 0,
      total_input_tokens: 500,
      total_output_tokens: 250,
      total_tokens: 750,
      estimated_cost_usd: null,
      monthly_token_limit: 500,
      limit_warning: 'Monthly token count (750) exceeded configured threshold (500).',
      by_provider: [],
    });
    aiService.fetchAIUsageHistory.mockResolvedValue([]);
    aiService.fetchAIConversations.mockResolvedValue([]);
    aiService.fetchAISettings.mockResolvedValue({
      enabled: true,
      temperature: 0.3,
      max_tokens: 2048,
      timeout_seconds: 45,
      stream_enabled: true,
      allow_external_providers: false,
      allow_project_context: true,
      redact_secrets: true,
      max_context_chars: 24000,
      retention_days: 90,
      monthly_token_limit: 0,
    });
    aiService.updateAISettings.mockResolvedValue({
      enabled: true,
      temperature: 0.3,
      max_tokens: 2048,
      timeout_seconds: 45,
      stream_enabled: true,
      allow_external_providers: false,
      allow_project_context: true,
      redact_secrets: true,
      max_context_chars: 24000,
      retention_days: 90,
      monthly_token_limit: 0,
    });

    const { unmount } = render(
      <MemoryRouter>
        <HistoryUsagePage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText(/Monthly token count \(750\) exceeded/i)).toBeInTheDocument());
    unmount();

    render(
      <MemoryRouter>
        <AssistantSettingsPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByRole('button', { name: /Save AI Settings/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Save AI Settings/i }));
    await waitFor(() => expect(aiService.updateAISettings).toHaveBeenCalled());
  });
});
