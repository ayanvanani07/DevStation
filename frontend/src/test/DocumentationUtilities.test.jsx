import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../services/apiClient';
import * as docService from '../services/documentationService';
import {
  analyzeAndTransformText,
  convertColorHex,
  convertTimestamp,
  encodeDecodeText,
  explainCronExpression,
  generateUuidV4,
  processJsonTool,
} from '../services/localUtilities';
import { ApiDocumentationViewerPage } from '../pages/Documentation/ApiDocumentationViewer';
import { DocumentationDashboardPage } from '../pages/Documentation/DocumentationDashboard';
import { DocumentationExplorerPage } from '../pages/Documentation/DocumentationExplorer';
import { DocumentationGeneratorPage } from '../pages/Documentation/DocumentationGenerator';
import { MarkdownEditorPage } from '../pages/Documentation/MarkdownEditor';
import { SnippetsManagerPage } from '../pages/Snippets/SnippetsManager';
import { DeveloperUtilityPage } from '../pages/Utilities/DeveloperUtilityPage';
import { EncodingUtilityPage } from '../pages/Utilities/EncodingUtilityPage';
import { JsonUtilityPage } from '../pages/Utilities/JsonUtilityPage';
import { SecurityUtilityPage } from '../pages/Utilities/SecurityUtilityPage';
import { TextUtilityPage } from '../pages/Utilities/TextUtilityPage';
import { YamlUtilityPage } from '../pages/Utilities/YamlUtilityPage';

vi.mock('../services/documentationService', () => ({
  listProjectDocFiles: vi.fn(),
  getProjectDocTree: vi.fn(),
  refreshProjectDocFiles: vi.fn(),
  searchDocumentation: vi.fn(),
  getProjectConfigurations: vi.fn(),
  listRecentDocHistory: vi.fn(),
  readDocFile: vi.fn(),
  saveDocFile: vi.fn(),
  createDocFile: vi.fn(),
  previewMarkdown: vi.fn(),
  listDocTemplates: vi.fn(),
  previewGeneratedDoc: vi.fn(),
  generateAndSaveDoc: vi.fn(),
  listProjectOpenApiDocs: vi.fn(),
  inspectOpenApiDocument: vi.fn(),
  validateOpenApiSpec: vi.fn(),
  listSnippets: vi.fn(),
  getSnippet: vi.fn(),
  createSnippet: vi.fn(),
  updateSnippet: vi.fn(),
  deleteSnippet: vi.fn(),
  exportSnippets: vi.fn(),
  runYamlUtility: vi.fn(),
  runHashUtility: vi.fn(),
  runRegexUtility: vi.fn(),
  runJwtDecodeUtility: vi.fn(),
  openProjectExternalEditor: vi.fn(),
}));

describe('Phase 11 Documentation, Snippets & Utilities', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [{ id: 1, name: 'DevStation', path: 'D:\\DevStation' }],
    });
  });

  it('verifies local utilities (JSON, encoding, text, UUID, timestamps, colors, cron)', () => {
    expect(processJsonTool('{"a":1}', 'format')).toBe('{\n  "a": 1\n}');
    expect(() => processJsonTool('{bad', 'validate')).toThrow(/Invalid JSON/);
    const b64 = encodeDecodeText('DevStation UTF8', 'b64_encode');
    expect(encodeDecodeText(b64, 'b64_decode')).toBe('DevStation UTF8');
    expect(encodeDecodeText('hello world?', 'url_encode')).toBe('hello%20world%3F');

    const metrics = analyzeAndTransformText('hello world\nhello world', '', 'duplicates');
    expect(metrics.lines).toBe(2);
    expect(metrics.words).toBe(4);
    expect(metrics.output).toContain('2x: hello world');

    expect(generateUuidV4()).toMatch(/^[0-9a-f-]{36}$/i);
    expect(convertTimestamp('1700000000', 'seconds').milliseconds).toBe(1700000000000);
    expect(convertColorHex('#18181B').rgb).toBe('rgb(24, 24, 27)');
    expect(explainCronExpression('*/5 * * * *').valid).toBe(true);
  });

  it('renders DocumentationDashboard and DocumentationExplorer safely', async () => {
    docService.listRecentDocHistory.mockResolvedValueOnce([]);
    docService.listProjectDocFiles.mockResolvedValue({
      total_files: 2,
      markdown_count: 1,
      openapi_count: 1,
      config_count: 0,
      files: [],
    });
    docService.searchDocumentation.mockResolvedValueOnce([
      {
        source_type: 'documentation',
        project_id: 1,
        project_name: 'DevStation',
        file_path: 'README.md',
        title: 'DevStation Overview',
        matched_context: 'Personal developer command center',
      },
    ]);

    render(
      <MemoryRouter initialEntries={['/documentation']}>
        <Routes>
          <Route path="/documentation" element={<DocumentationDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DevStation')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText('Search documentation'), { target: { value: 'command' } });
    fireEvent.click(screen.getByRole('button', { name: /Search/i }));
    await waitFor(() => {
      expect(screen.getByText('DevStation Overview')).toBeInTheDocument();
    });

    docService.getProjectDocTree.mockResolvedValueOnce([
      { name: 'README.md', path: 'README.md', node_type: 'file', category: 'reference', children: [] },
    ]);
    docService.getProjectConfigurations.mockResolvedValueOnce([]);
    docService.readDocFile.mockResolvedValueOnce({
      project_id: 1,
      file_path: 'README.md',
      name: 'README.md',
      category: 'markdown',
      size_bytes: 20,
      modified_at: '2026-12-22T10:00:00Z',
      content: '# Hello',
      sanitized_html: '<h1>Hello</h1>',
    });

    render(
      <MemoryRouter initialEntries={['/documentation/projects/1']}>
        <Routes>
          <Route path="/documentation/projects/:projectId" element={<DocumentationExplorerPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('README.md')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByText('README.md'));
    await waitFor(() => {
      expect(screen.getByText('Hello')).toBeInTheDocument();
    });
  });

  it('renders MarkdownEditor with unsaved warning + Generator overwrite confirmation', async () => {
    docService.previewMarkdown.mockResolvedValue({ sanitized_html: '<h1>Edited</h1>', headings: [], blocked_elements: [] });
    docService.saveDocFile.mockRejectedValueOnce(new Error('File already exists (confirm_overwrite=true required)'));
    docService.saveDocFile.mockResolvedValueOnce({ file_path: 'README.md', sanitized_html: '<h1>Edited</h1>' });

    render(
      <MemoryRouter initialEntries={['/documentation/editor']}>
        <Routes>
          <Route path="/documentation/editor" element={<MarkdownEditorPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Markdown source')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText('Markdown source'), { target: { value: '# Edited' } });
    expect(screen.getByText('Unsaved Changes')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Save' }));
    await waitFor(() => {
      expect(screen.getByText('Confirm File Overwrite')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Overwrite File' }));
    await waitFor(() => {
      expect(screen.getByText(/Saved README.md cleanly/)).toBeInTheDocument();
    });

    docService.listDocTemplates.mockResolvedValueOnce([
      { id: 1, name: 'README Template', template_type: 'readme', template_content: '# {{project_name}}' },
    ]);
    docService.previewGeneratedDoc.mockResolvedValueOnce({
      generated_markdown: '# DevStation Draft',
      sanitized_html: '<h1>DevStation Draft</h1>',
      missing_fields: ['dev_command'],
    });

    render(
      <MemoryRouter initialEntries={['/documentation/generator']}>
        <Routes>
          <Route path="/documentation/generator" element={<DocumentationGeneratorPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('README Template')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Preview Draft/i }));
    await waitFor(() => {
      expect(screen.getByDisplayValue('# DevStation Draft')).toBeInTheDocument();
    });
  });

  it('renders ApiDocumentationViewer and SnippetsManager workflows', async () => {
    docService.listProjectOpenApiDocs.mockResolvedValueOnce([]);
    docService.validateOpenApiSpec.mockResolvedValueOnce({
      valid: true,
      title: 'Users API',
      openapi_version: '3.0.3',
      endpoint_count: 1,
      servers: ['http://127.0.0.1:8000'],
      tags: ['users'],
      errors: [],
      unsupported_features: [],
      endpoints: [
        {
          id: 'GET:/users',
          method: 'GET',
          path: '/users',
          summary: 'List users',
          tags: ['users'],
          parameters: [],
          security: [],
          workbench_prefill: { name: 'List users', method: 'GET', url: 'http://127.0.0.1:8000/users', configuration: {} },
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/documentation/api']}>
        <Routes>
          <Route path="/documentation/api" element={<ApiDocumentationViewerPage />} />
        </Routes>
      </MemoryRouter>
    );

    fireEvent.change(screen.getByLabelText('Custom OpenAPI JSON or YAML'), { target: { value: 'openapi: 3.0.3' } });
    fireEvent.click(screen.getByRole('button', { name: /Validate & Inspect Spec/i }));
    await waitFor(() => {
      expect(screen.getByText('/users')).toBeInTheDocument();
    });
    expect(screen.getByRole('button', { name: /Open in API Workbench/i })).toBeInTheDocument();

    docService.listSnippets.mockResolvedValueOnce([
      { id: 5, title: 'Pytest fixture', language: 'python', code_content: 'import pytest', tags: ['test'], is_favorite: false },
    ]);
    docService.deleteSnippet.mockResolvedValueOnce({ deleted: true });

    render(
      <MemoryRouter initialEntries={['/snippets']}>
        <Routes>
          <Route path="/snippets" element={<SnippetsManagerPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Pytest fixture')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText('Delete Pytest fixture'));
    expect(screen.getByText('Delete Code Snippet')).toBeInTheDocument();
  });

  it('renders JSON, YAML, Encoding, Text, Hash/JWT, and Developer utility pages', async () => {
    render(
      <MemoryRouter initialEntries={['/utilities/json']}>
        <Routes>
          <Route path="/utilities/json" element={<JsonUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.change(screen.getByLabelText('JSON Input'), { target: { value: '{invalid' } });
    fireEvent.click(screen.getByRole('button', { name: 'Validate' }));
    expect(screen.getByRole('alert')).toBeInTheDocument();

    docService.runYamlUtility.mockResolvedValueOnce({ output: '{\n  "k": 1\n}' });
    render(
      <MemoryRouter initialEntries={['/utilities/yaml']}>
        <Routes>
          <Route path="/utilities/yaml" element={<YamlUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole('button', { name: 'YAML to JSON' }));
    await waitFor(() => {
      expect(screen.getByLabelText('YAML Output').value).toContain('"k": 1');
    });

    render(
      <MemoryRouter initialEntries={['/utilities/encoding']}>
        <Routes>
          <Route path="/utilities/encoding" element={<EncodingUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole('button', { name: 'Base64 Encode' }));
    expect(screen.getByLabelText('Encoding Output').value).toBe('SGVsbG8gRGV2U3RhdGlvbiE=');

    render(
      <MemoryRouter initialEntries={['/utilities/text']}>
        <Routes>
          <Route path="/utilities/text" element={<TextUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole('button', { name: 'UPPERCASE' }));
    expect(screen.getByLabelText('Text Output').value).toContain('ALPHA BETA');

    docService.runJwtDecodeUtility.mockResolvedValueOnce({
      header: { alg: 'HS256' },
      payload: { sub: '42' },
      signature_verified: false,
      security_notice: 'Signature has NOT been verified.',
    });
    render(
      <MemoryRouter initialEntries={['/utilities/security']}>
        <Routes>
          <Route path="/utilities/security" element={<SecurityUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.change(screen.getByLabelText('JWT Token Input'), { target: { value: 'a.b.c' } });
    fireEvent.click(screen.getByRole('button', { name: 'Decode JWT Structure' }));
    await waitFor(() => {
      expect(screen.getByText('Signature has NOT been verified.')).toBeInTheDocument();
    });

    render(
      <MemoryRouter initialEntries={['/utilities/developer']}>
        <Routes>
          <Route path="/utilities/developer" element={<DeveloperUtilityPage />} />
        </Routes>
      </MemoryRouter>
    );
    fireEvent.click(screen.getByRole('button', { name: 'Convert' }));
    expect(screen.getByText(/Milliseconds:/)).toBeInTheDocument();
  });
});
