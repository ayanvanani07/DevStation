import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { APIWorkbenchPage } from '../pages/APIWorkbench/APIWorkbench';
import { CollectionsPage } from '../pages/APIWorkbench/Collections';
import { EnvironmentsPage } from '../pages/APIWorkbench/Environments';
import { HistoryPage } from '../pages/APIWorkbench/History';
import { ImportExportPage } from '../pages/APIWorkbench/ImportExport';
import * as apiWorkbenchService from '../services/apiWorkbenchService';

vi.mock('../services/apiWorkbenchService');

const SAMPLE_ENV = {
  id: 1,
  name: 'Local Development',
  description: 'Local FastAPI agent variables',
  is_active: true,
  scope: 'environment',
  collection_id: null,
  variables: [
    {
      id: 10,
      key: 'base_url',
      value: 'http://127.0.0.1:8765',
      masked_value: null,
      is_sensitive: false,
      has_secret: false,
    },
    {
      id: 11,
      key: 'api_token',
      value: null,
      masked_value: '••••••••1234',
      is_sensitive: true,
      has_secret: true,
    },
  ],
  created_at: '2026-12-22T02:00:00Z',
  updated_at: '2026-12-22T02:00:00Z',
};

const SAMPLE_REQUEST = {
  id: 42,
  collection_id: 5,
  folder_id: null,
  name: 'Agent Health Check',
  method: 'GET',
  url: '{{base_url}}/api/v1/health',
  position: 0,
  configuration: {
    headers: [{ key: 'Accept', value: 'application/json', enabled: true }],
    query_params: [],
    body: { type: 'none', text: '', form_fields: [], multipart_fields: [] },
    auth: { type: 'bearer', token_template: '{{api_token}}', has_secret: false },
    assertions: [
      { id: 'a1', type: 'status_code', target: '', expected: '200', enabled: true },
    ],
    timeout_seconds: 15,
    follow_redirects: true,
    verify_tls: true,
    confirm_insecure_tls: false,
  },
  created_at: '2026-12-22T02:00:00Z',
  updated_at: '2026-12-22T02:00:00Z',
};

const SAMPLE_COLLECTION = {
  id: 5,
  name: 'DevStation Core API',
  description: 'Core local agent endpoints',
  workspace_id: null,
  folder_count: 1,
  request_count: 1,
  folders: [
    {
      id: 9,
      collection_id: 5,
      parent_folder_id: null,
      name: 'System',
      position: 0,
      created_at: '2026-12-22T02:00:00Z',
      updated_at: '2026-12-22T02:00:00Z',
    },
  ],
  requests: [SAMPLE_REQUEST],
  created_at: '2026-12-22T02:00:00Z',
  updated_at: '2026-12-22T02:00:00Z',
};

const SAMPLE_EXEC_RESPONSE = {
  success: true,
  status_code: 200,
  status_text: 'OK',
  final_url: 'http://127.0.0.1:8765/api/v1/health',
  redacted_url: 'http://127.0.0.1:8765/api/v1/health',
  duration_ms: 14.2,
  size_bytes: 64,
  content_type: 'application/json',
  is_json: true,
  is_binary: false,
  is_html: false,
  truncated: false,
  pretty_body: '{\n  "status": "healthy"\n}',
  raw_body: '{"status": "healthy"}',
  binary_base64: null,
  headers: [{ key: 'content-type', value: 'application/json' }],
  cookies: [],
  notice: null,
  unresolved_variables: [],
  assertions: {
    total: 1,
    passed: 1,
    failed: 0,
    results: [
      {
        type: 'status_code',
        target: null,
        expected: '200',
        actual: '200',
        passed: true,
        message: 'Status code matched 200.',
      },
    ],
  },
  history_id: 99,
  client_context: 'local_desktop',
};

describe('Phase 6 API Workbench Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    apiWorkbenchService.fetchApiCollections.mockResolvedValue([SAMPLE_COLLECTION]);
    apiWorkbenchService.fetchSavedRequests.mockResolvedValue([SAMPLE_REQUEST]);
    apiWorkbenchService.fetchSavedRequest.mockResolvedValue(SAMPLE_REQUEST);
    apiWorkbenchService.fetchApiEnvironments.mockResolvedValue([SAMPLE_ENV]);
    apiWorkbenchService.executeApiRequest.mockResolvedValue(SAMPLE_EXEC_RESPONSE);
    apiWorkbenchService.createApiCollection.mockResolvedValue({
      ...SAMPLE_COLLECTION,
      id: 6,
      name: 'New Collection',
      folders: [],
      requests: [],
      folder_count: 0,
      request_count: 0,
    });
    apiWorkbenchService.fetchApiHistory.mockResolvedValue([
      {
        id: 99,
        saved_request_id: 42,
        collection_id: 5,
        request_name: 'Agent Health Check',
        method: 'GET',
        redacted_url: 'http://127.0.0.1:8765/api/v1/health?token=%5BREDACTED%5D',
        status_code: 200,
        duration_ms: 14.2,
        response_size: 64,
        response_content_type: 'application/json',
        execution_status: 'success',
        error_message: null,
        assertions_summary: { total: 1, passed: 1, failed: 0 },
        executed_at: '2026-12-22T02:05:00Z',
      },
    ]);
  });

  it('renders workbench, edits method/URL/tabs, executes request, and displays response', async () => {
    render(
      <MemoryRouter initialEntries={['/api-workbench']}>
        <Routes>
          <Route path="/api-workbench" element={<APIWorkbenchPage />} />
          <Route path="/api-workbench/requests/:requestId" element={<APIWorkbenchPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DevStation Core API')).toBeInTheDocument();
    });

    // Select saved request from sidebar
    fireEvent.click(screen.getByText('Agent Health Check'));
    await waitFor(() => {
      expect(screen.getByDisplayValue('{{base_url}}/api/v1/health')).toBeInTheDocument();
    });

    // Change method to POST and inspect Body tab
    fireEvent.change(screen.getByLabelText('HTTP method'), { target: { value: 'POST' } });
    fireEvent.click(screen.getByRole('button', { name: 'Body' }));
    expect(screen.getByLabelText('Request body type')).toBeInTheDocument();

    // Switch to Auth tab & verify OAuth 2.0 planned badge
    fireEvent.click(screen.getByRole('button', { name: 'Auth' }));
    expect(screen.getByText('OAuth 2.0: Planned')).toBeInTheDocument();

    // Execute request
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));
    await waitFor(() => {
      expect(apiWorkbenchService.executeApiRequest).toHaveBeenCalledTimes(1);
    });
    expect(screen.getByText(/200 OK/i)).toBeInTheDocument();
    expect(screen.getByText(/14\.2 ms/)).toBeInTheDocument();
    expect(screen.getByRole('button', { name: /cURL/i })).toBeInTheDocument();

    // Toggle Collections panel collapse cleanly
    fireEvent.click(screen.getByRole('button', { name: /Hide collections panel/i }));
    expect(screen.queryByText('DevStation Core API')).not.toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /Show collections panel/i }));
    expect(screen.getByText('DevStation Core API')).toBeInTheDocument();
  }, 15000);

  it('displays error banner cleanly when request execution fails', async () => {
    apiWorkbenchService.executeApiRequest.mockRejectedValueOnce(
      new Error('SSRF protection blocked metadata IP.')
    );

    render(
      <MemoryRouter initialEntries={['/api-workbench']}>
        <Routes>
          <Route path="/api-workbench" element={<APIWorkbenchPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DevStation Core API')).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Request URL'), {
      target: { value: 'http://169.254.169.254/latest' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Send' }));

    await waitFor(() => {
      expect(screen.getByText('SSRF protection blocked metadata IP.')).toBeInTheDocument();
    });
  });

  it('renders collections page and creates a collection', async () => {
    render(
      <MemoryRouter initialEntries={['/api-workbench/collections']}>
        <Routes>
          <Route path="/api-workbench/collections" element={<CollectionsPage />} />
          <Route path="/api-workbench/collections/:collectionId" element={<CollectionsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText('DevStation Core API').length).toBeGreaterThan(0);
    });

    fireEvent.click(screen.getByRole('button', { name: 'New Collection' }));
    fireEvent.change(screen.getByLabelText('Collection Name'), {
      target: { value: 'New Collection' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Create Collection' }));

    await waitFor(() => {
      expect(apiWorkbenchService.createApiCollection).toHaveBeenCalledWith({
        name: 'New Collection',
        description: null,
      });
    });
  });

  it('renders environments with masked sensitive variables and vault policy', async () => {
    render(
      <MemoryRouter initialEntries={['/api-workbench/environments']}>
        <Routes>
          <Route path="/api-workbench/environments" element={<EnvironmentsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Local Development')).toBeInTheDocument();
    });
    expect(screen.getByText('api_token')).toBeInTheDocument();
    expect(screen.getByText('••••••••1234')).toBeInTheDocument();
    expect(screen.getByText('Encrypted Secret')).toBeInTheDocument();
  });

  it('renders history list and requires confirmation to clear history', async () => {
    apiWorkbenchService.clearApiHistory.mockResolvedValueOnce({ cleared: true });

    render(
      <MemoryRouter initialEntries={['/api-workbench/history']}>
        <Routes>
          <Route path="/api-workbench/history" element={<HistoryPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Agent Health Check')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Clear History' }));
    expect(screen.getByText('Clear API Execution History')).toBeInTheDocument();
    fireEvent.click(screen.getAllByRole('button', { name: 'Clear History' }).pop());

    await waitFor(() => {
      expect(apiWorkbenchService.clearApiHistory).toHaveBeenCalledTimes(1);
    });
  });

  it('renders import/export page and runs import preview', async () => {
    apiWorkbenchService.importApiCollection.mockResolvedValueOnce({
      detected_format: 'postman_v2_1',
      collection_name: 'Imported API',
      description: null,
      folders_count: 1,
      requests_count: 1,
      preview_requests: [
        { name: 'Ping', method: 'GET', url: 'http://127.0.0.1:8765/api/v1/health', folder_name: null },
      ],
      unsupported_features: [],
      warnings: [],
      imported_collection_id: null,
    });

    render(
      <MemoryRouter initialEntries={['/api-workbench/import-export']}>
        <Routes>
          <Route path="/api-workbench/import-export" element={<ImportExportPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText(/DevStation Core API/)).toBeInTheDocument();
    });

    fireEvent.change(screen.getByLabelText('Or Paste JSON / YAML Content'), {
      target: { value: '{"info":{"name":"Imported API"},"item":[]}' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Preview Import' }));

    await waitFor(() => {
      expect(screen.getByText('Imported API')).toBeInTheDocument();
      expect(screen.getByText('Ping')).toBeInTheDocument();
    });
  });
});
