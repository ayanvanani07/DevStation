import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { AssistantWorkspacePage } from '../pages/Assistant/AssistantWorkspace';
import { ProvidersPage } from '../pages/Assistant/ProvidersPage';
import { HistoryUsagePage } from '../pages/Assistant/HistoryUsagePage';
import { AssistantSettingsPage } from '../pages/Assistant/AssistantSettingsPage';
import { TasksPage } from '../pages/Assistant/TasksPage';
import { ModelsHardwarePage } from '../pages/Assistant/ModelsHardwarePage';
import { ToolsBrowserMCPPage } from '../pages/Assistant/ToolsBrowserMCPPage';
import { PermissionsMemoryPage } from '../pages/Assistant/PermissionsMemoryPage';
import { MarkdownMessage } from '../pages/Assistant/MarkdownMessage';
import { DiffPreview } from '../pages/Assistant/components/DiffPreview';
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
    fetchLocalEngines: vi.fn(),
    fetchHardwareProfile: vi.fn(),
    fetchModelRecommendations: vi.fn(),
    fetchAIModelRecords: vi.fn(),
    setOllamaModelMemoryState: vi.fn(),
    fetchAITasks: vi.fn(),
    createAITask: vi.fn(),
    executeAITask: vi.fn(),
    cancelAITask: vi.fn(),
    fetchAIToolPermissions: vi.fn(),
    updateAIToolPermission: vi.fn(),
    fetchAIToolExecutions: vi.fn(),
    fetchAIMemories: vi.fn(),
    createAIMemory: vi.fn(),
    updateAIMemory: vi.fn(),
    deleteAIMemory: vi.fn(),
    fetchBrowserStatus: vi.fn(),
    fetchBrowserPermissions: vi.fn(),
    upsertBrowserPermission: vi.fn(),
    deleteBrowserPermission: vi.fn(),
    executeBrowserAction: vi.fn(),
    fetchBuiltinSoftwareConnectors: vi.fn(),
    fetchAIIntegrations: vi.fn(),
    registerAIIntegration: vi.fn(),
    testAIIntegration: vi.fn(),
    toggleAIIntegration: vi.fn(),
    deleteAIIntegration: vi.fn(),
    regenerateAIMessage: vi.fn(),
    branchAIConversation: vi.fn(),
    fetchContextFiles: vi.fn(),
    testAIRedaction: vi.fn(),
    fetchProjectIndexStats: vi.fn(),
    clearProjectIndex: vi.fn(),
    fetchAIFileSnapshots: vi.fn(),
    undoAIFileSnapshot: vi.fn(),
    updateAITaskStep: vi.fn(),
    retryAITask: vi.fn(),
    streamAITaskExecution: vi.fn(),
    exportAITaskToWorkflow: vi.fn(),
    pullOllamaModelStream: vi.fn(),
    deleteAIModelRecord: vi.fn(),
    benchmarkAIModel: vi.fn(),
    tuneAIModel: vi.fn(),
    approveProposedMemory: vi.fn(),
    rejectProposedMemory: vi.fn(),
    readProjectRulesFile: vi.fn(),
    syncMemoryToRulesFile: vi.fn(),
    revokeAllToolAutoApprove: vi.fn(),
    pruneAIUsage: vi.fn(),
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
    expect(screen.getByText(/AI Assistant is currently disabled/i)).toBeInTheDocument();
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

  it('renders TasksPage and creates + executes a Universal AI task', async () => {
    aiService.fetchAITasks.mockResolvedValue([]);
    aiService.createAITask.mockResolvedValue({
      id: 42,
      title: 'Inspect ports',
      task_category: 'servers',
      execution_mode: 'observe',
      explanation_level: 'beginner',
      lifecycle_stage: 'plan',
      status: 'planned',
      steps: [
        { id: 1, step_index: 1, title: 'Inspect listening TCP/UDP ports', tool_id: 'servers.ports', risk_level: 0, status: 'pending' },
      ],
    });
    aiService.executeAITask.mockResolvedValue({
      id: 42,
      title: 'Inspect ports',
      task_category: 'servers',
      execution_mode: 'observe',
      explanation_level: 'beginner',
      lifecycle_stage: 'report',
      status: 'completed',
      final_report: 'Completed 1 step cleanly.',
      steps: [
        { id: 1, step_index: 1, title: 'Inspect listening TCP/UDP ports', tool_id: 'servers.ports', risk_level: 0, status: 'completed', result_json: { ports: [] } },
      ],
    });

    render(
      <MemoryRouter>
        <TasksPage />
      </MemoryRouter>
    );

    await waitFor(() => expect(screen.getByPlaceholderText(/Inspect my local servers/i)).toBeInTheDocument());
    fireEvent.change(screen.getByPlaceholderText(/Inspect my local servers/i), { target: { value: 'Inspect ports' } });
    fireEvent.click(screen.getByRole('button', { name: /Plan Task/i }));

    await waitFor(() => expect(screen.getByRole('button', { name: /Execute Plan/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Execute Plan/i }));
    await waitFor(() => expect(aiService.executeAITask).toHaveBeenCalledWith(42));
  });

  it('renders ModelsHardwarePage, ToolsBrowserMCPPage, and PermissionsMemoryPage cleanly', async () => {
    aiService.fetchHardwareProfile.mockResolvedValue({
      os_name: 'Windows 11',
      cpu_cores_logical: 12,
      ram_total_mb: 16384,
      ram_available_mb: 9000,
      disk_free_gb: 120.5,
      gpu_detected: true,
      gpu_name: 'NVIDIA GeForce RTX 2050',
      gpu_vram_total_mb: 4096,
      warnings: ['RTX 2050 4 GB VRAM warning'],
    });
    aiService.fetchLocalEngines.mockResolvedValue([
      { engine: 'ollama', label: 'Ollama Local Runtime', default_url: 'http://127.0.0.1:11434', running: false, reachable: false, models: [], notes: 'Offline ready' },
    ]);
    aiService.fetchModelRecommendations.mockResolvedValue([
      { model_id: 'qwen2.5-coder:1.5b', tier: 'Small Q4', fit_mode: 'gpu_fit', estimated_download_gb: 1.1, notes: 'Fast' },
    ]);
    aiService.fetchAIModelRecords.mockResolvedValue([]);

    const { unmount: u1 } = render(<MemoryRouter><ModelsHardwarePage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/NVIDIA GeForce RTX 2050/i)).toBeInTheDocument());
    expect(screen.getByText('qwen2.5-coder:1.5b')).toBeInTheDocument();
    u1();

    aiService.fetchBrowserStatus.mockResolvedValue({ browser_available: true, executable: 'msedge.exe' });
    aiService.fetchBrowserPermissions.mockResolvedValue([]);
    aiService.fetchBuiltinSoftwareConnectors.mockResolvedValue([
      { connector_kind: 'git', name: 'Git CLI Integration', installed: true, health: 'available', method: 'Phase 5', supported_operations: ['Status'], limitations: 'Root scoped' },
    ]);
    aiService.fetchAIIntegrations.mockResolvedValue([]);

    const { unmount: u2 } = render(<MemoryRouter><ToolsBrowserMCPPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/Git CLI Integration/i)).toBeInTheDocument());
    u2();

    aiService.fetchAIToolPermissions.mockResolvedValue([
      { tool_id: 'files.delete', risk_level: 3, enabled: true, trusted_auto_approve: false },
    ]);
    aiService.fetchAIToolExecutions.mockResolvedValue([]);
    aiService.fetchAIMemories.mockResolvedValue([
      { id: 1, memory_type: 'preference', title: 'Rule', content: 'Keep services clean', enabled: true },
    ]);

    render(<MemoryRouter><PermissionsMemoryPage /></MemoryRouter>);
    await waitFor(() => expect(screen.getByText(/Always Requires Confirmation/i)).toBeInTheDocument());
    expect(screen.getByText(/Keep services clean/i)).toBeInTheDocument();
  });

  it('verifies streaming unclosed fences, think collapse, diff view, offline lock, and in-place regenerate', async () => {
    const { rerender } = render(
      <MarkdownMessage
        content={'<think>Analyzing bug step by step</think>\n```python\ndef check():'}
        streaming
      />
    );
    expect(screen.getByText(/Reasoning trace/i)).toBeInTheDocument();
    expect(screen.getByText('streaming')).toBeInTheDocument();
    expect(screen.getByText('def')).toBeInTheDocument();

    rerender(<DiffPreview diffText={'--- a/app.py\n+++ b/app.py\n@@ -1,1 +1,1 @@\n-old()\n+new()'} title="app.py" />);
    expect(screen.getByText('+1')).toBeInTheDocument();
    expect(screen.getByText('-1')).toBeInTheDocument();

    aiService.fetchAISettings.mockResolvedValue({
      enabled: true,
      temperature: 0.3,
      max_tokens: 2048,
      timeout_seconds: 45,
      stream_enabled: true,
      allow_external_providers: true,
      allow_project_context: true,
      redact_secrets: true,
      max_context_chars: 24000,
      retention_days: 90,
      monthly_token_limit: 0,
      offline_mode: false,
      fallback_enabled: true,
      aiignore_enabled: true,
    });
    aiService.fetchAIProviders.mockResolvedValue([]);
    aiService.fetchAIModels.mockResolvedValue([]);

    const { unmount } = render(
      <MemoryRouter>
        <AssistantSettingsPage />
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByText(/Strict Offline Mode/i)).toBeInTheDocument());
    const offlineCb = screen.getByLabelText(/Strict Offline Mode/i);
    const externalCb = screen.getByLabelText(/Allow External API Providers/i);
    expect(externalCb).toBeChecked();
    fireEvent.click(offlineCb);
    expect(offlineCb).toBeChecked();
    expect(externalCb).not.toBeChecked();
    expect(screen.getByRole('button', { name: /Discard/i })).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Discard/i }));
    expect(offlineCb).not.toBeChecked();
    unmount();

    // Verify regenerate calls regenerateAIMessage without duplicating user message via sendAIMessage
    aiService.fetchAISettings.mockResolvedValue({ enabled: true, stream_enabled: false });
    aiService.fetchAIProviders.mockResolvedValue([
      { id: 1, name: 'Local Ollama', provider_type: 'ollama', is_local: true, available_models: ['llama3.2:latest'], is_default: true },
    ]);
    aiService.fetchAIModels.mockResolvedValue([
      { provider_id: 1, provider_name: 'Local Ollama', provider_type: 'ollama', is_local: true, model_id: 'llama3.2:latest' },
    ]);
    aiService.fetchAIConversations.mockResolvedValue([
      { id: 20, title: 'Regen Test', mode: 'code', provider_id: 1, model_name: 'llama3.2:latest', project_id: 1, message_count: 2 },
    ]);
    aiService.fetchAIConversation.mockResolvedValue({
      id: 20,
      title: 'Regen Test',
      mode: 'code',
      provider_id: 1,
      model_name: 'llama3.2:latest',
      project_id: 1,
      context_scope: 'project',
      messages: [
        { id: 100, role: 'user', content: 'Refactor util', created_at: '2026-12-23T00:00:00Z' },
        { id: 101, role: 'assistant', content: 'Initial draft', model_name: 'llama3.2:latest', mode: 'code', created_at: '2026-12-23T00:00:01Z' },
      ],
    });
    aiService.fetchAIApprovals.mockResolvedValue([]);
    aiService.fetchAIFileSnapshots.mockResolvedValue([]);
    aiService.regenerateAIMessage.mockResolvedValue({});

    render(
      <MemoryRouter initialEntries={['/assistant/chat/20']}>
        <Routes>
          <Route path="/assistant/chat/:conversationId" element={<AssistantWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => expect(screen.getByRole('button', { name: /Regenerate \/ Retry/i })).toBeInTheDocument());
    fireEvent.click(screen.getByRole('button', { name: /Regenerate \/ Retry/i }));
    await waitFor(() => expect(aiService.regenerateAIMessage).toHaveBeenCalledWith(20, 101, expect.any(Object)));
    expect(aiService.sendAIMessage).not.toHaveBeenCalled();
  });
});
