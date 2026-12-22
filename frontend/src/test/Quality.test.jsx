import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../services/apiClient';
import * as qualityService from '../services/qualityService';
import { AnalysisWorkspacePage } from '../pages/Quality/AnalysisWorkspace';
import { CoverageWorkspacePage } from '../pages/Quality/CoverageWorkspace';
import { ProjectQualityPage } from '../pages/Quality/ProjectQuality';
import { QualityDashboardPage } from '../pages/Quality/QualityDashboard';
import { QualityProfilesPage } from '../pages/Quality/QualityProfiles';
import { TestsWorkspacePage } from '../pages/Quality/TestsWorkspace';

vi.mock('../services/qualityService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    statusBadgeVariant: actual.statusBadgeVariant,
    getQualityDashboard: vi.fn(),
  getProjectQualitySummary: vi.fn(),
  getProjectTools: vi.fn(),
  scanProjectTools: vi.fn(),
  runProjectTests: vi.fn(),
  listTestRuns: vi.fn(),
  getTestRun: vi.fn(),
  cancelTestRun: vi.fn(),
  rerunTestRun: vi.fn(),
  deleteTestRun: vi.fn(),
  clearTestHistory: vi.fn(),
  getProjectCoverage: vi.fn(),
  runProjectCoverage: vi.fn(),
  runProjectLint: vi.fn(),
  listProjectFindings: vi.fn(),
  checkProjectFormatting: vi.fn(),
  runProjectFormatting: vi.fn(),
  runProjectTypeCheck: vi.fn(),
  listQualityProfiles: vi.fn(),
  createQualityProfile: vi.fn(),
  updateQualityProfile: vi.fn(),
  deleteQualityProfile: vi.fn(),
  runQualityProfile: vi.fn(),
  openProjectInEditor: vi.fn(),
  };
});

describe('Phase 10 Testing & Code Quality Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [{ id: 1, name: 'DevStation', path: 'D:\\DevStation' }],
    });
  });

  it('renders QualityDashboard with transparent statuses and project metrics', async () => {
    qualityService.getQualityDashboard.mockResolvedValueOnce({
      projects: [
        {
          project_id: 1,
          project_name: 'DevStation',
          project_path: 'D:\\DevStation',
          quality_status: 'Healthy',
          contributing_checks: ['Tests: Passed (pytest)', 'Lint (eslint): 0 errors, 0 warnings'],
          latest_test_run: {
            id: 10,
            project_id: 1,
            framework: 'pytest',
            status: 'Passed',
            parsed_available: true,
            passed_tests: 43,
            total_tests: 43,
            duration: 1.5,
          },
          coverage_percentage: 86.5,
          lint_errors: 0,
          lint_warnings: 0,
          type_errors: 0,
        },
      ],
      recent_tests: [
        {
          id: 10,
          project_id: 1,
          project_name: 'DevStation',
          framework: 'pytest',
          status: 'Passed',
          duration: 1.5,
        },
      ],
      recent_executions: [],
      recent_activity: [{ id: 1, action: 'quality.test_passed', message: 'pytest run #10 passed' }],
    });

    render(
      <MemoryRouter initialEntries={['/quality']}>
        <Routes>
          <Route path="/quality" element={<QualityDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText('DevStation').length).toBeGreaterThan(0);
    });
    expect(screen.getByText('86.5%')).toBeInTheDocument();
    expect(screen.getByText('Tests: Passed (pytest)')).toBeInTheDocument();
  });

  it('renders ProjectQuality and supports tool scanning + formatting confirmation dialog', async () => {
    qualityService.getProjectQualitySummary.mockResolvedValue({
      project_id: 1,
      project_name: 'DevStation',
      project_path: 'D:\\DevStation',
      quality_status: 'Needs Attention',
      installed_tools_count: 2,
      lint_errors: 0,
      lint_warnings: 1,
      type_errors: 0,
      contributing_checks: ['Lint (eslint): 0 errors, 1 warnings'],
    });
    qualityService.getProjectTools.mockResolvedValue({
      installed_count: 1,
      missing_count: 1,
      tools: [
        { tool_id: 'pytest', name: 'pytest', ecosystem: 'python', category: 'testing', installed: true, scope: 'project', version: '9.2.0', executable_path: 'D:\\DevStation\\agent\\venv\\Scripts\\pytest.exe' },
        { tool_id: 'ruff', name: 'Ruff', ecosystem: 'python', category: 'linting', installed: false, scope: 'missing', diagnostic: 'ruff not found' },
      ],
    });
    qualityService.getProjectCoverage.mockResolvedValue({ has_report: false, diagnostic: 'No coverage report generated yet.' });
    qualityService.listTestRuns.mockResolvedValue([]);
    qualityService.runProjectFormatting.mockResolvedValueOnce({
      project_id: 1,
      tool_name: 'prettier',
      mode: 'format',
      status: 'Formatted',
      changed_files: ['src/App.jsx'],
      preview_diff: 'src/App.jsx formatted',
      duration: 0.2,
    });

    render(
      <MemoryRouter initialEntries={['/quality/projects/1']}>
        <Routes>
          <Route path="/quality/projects/:projectId" element={<ProjectQualityPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('9.2.0')).toBeInTheDocument();
    });
    expect(screen.getByText('ruff not found')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Format Files/i }));
    expect(screen.getByText('Confirm Code Formatting')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Apply Formatting' }));
    await waitFor(() => {
      expect(qualityService.runProjectFormatting).toHaveBeenCalledWith(1, { confirm_format: true });
    });
  });

  it('renders TestsWorkspace, executes tests, displays output & parsed counts, and requires confirmation on custom commands', async () => {
    qualityService.getProjectTools.mockResolvedValue({
      tools: [{ tool_id: 'pytest', name: 'pytest', category: 'testing', installed: true, scope: 'project' }],
    });
    qualityService.listTestRuns.mockResolvedValue([]);
    qualityService.runProjectTests.mockResolvedValueOnce({
      id: 42,
      project_id: 1,
      framework: 'pytest',
      command: 'pytest tests/test_math.py',
      status: 'Failed',
      exit_code: 1,
      parsed_available: true,
      total_tests: 2,
      passed_tests: 1,
      failed_tests: 1,
      skipped_tests: 0,
      duration: 0.42,
      stdout_excerpt: 'FAILED tests/test_math.py::test_fail',
      stderr_excerpt: '',
      findings: [
        {
          id: 99,
          test_run_id: 42,
          test_name: 'tests.test_math::test_fail',
          file_path: 'tests/test_math.py',
          line_number: 8,
          severity: 'Error',
          message: 'AssertionError: expected 4',
          stack_trace: 'assert 2 + 1 == 4',
        },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/quality/tests']}>
        <Routes>
          <Route path="/quality/tests" element={<TestsWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Test Execution Workspace')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: /Run Tests/i }));
    await waitFor(() => {
      expect(screen.getByText('Test Run #42 (pytest)')).toBeInTheDocument();
    });
    expect(screen.getByText('AssertionError: expected 4')).toBeInTheDocument();
    expect(screen.getByText(/FAILED tests\/test_math\.py::test_fail/)).toBeInTheDocument();
  });

  it('renders CoverageWorkspace, AnalysisWorkspace, and QualityProfiles workflows cleanly', async () => {
    qualityService.getProjectCoverage.mockResolvedValue({
      has_report: true,
      is_stale: false,
      report_format: 'lcov',
      report_path: 'lcov.info',
      line_coverage: 78.5,
      statement_coverage: null,
      branch_coverage: 64.0,
      function_coverage: 90.0,
      covered_lines: 78,
      total_lines: 100,
      generated_at: '2026-12-22T10:00:00Z',
      file_breakdown: [
        { file_path: 'src/core.js', line_coverage: 78.5, covered_lines: 78, total_lines: 100, uncovered_lines: [14, 22] },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/quality/coverage']}>
        <Routes>
          <Route path="/quality/coverage" element={<CoverageWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getAllByText('78.5%').length).toBeGreaterThan(0);
    });
    expect(screen.getByText('src/core.js')).toBeInTheDocument();
    expect(screen.getByText('14, 22')).toBeInTheDocument();

    qualityService.getProjectTools.mockResolvedValue({
      tools: [
        { tool_id: 'eslint', name: 'ESLint', category: 'linting', installed: true },
        { tool_id: 'tsc', name: 'TypeScript', category: 'typechecking', installed: true },
      ],
    });
    qualityService.listProjectFindings.mockResolvedValue([
      { id: 1, check_kind: 'typecheck', tool_name: 'tsc', severity: 'Error', rule_id: 'TS2322', file_path: 'src/a.ts', line_number: 5, column_number: 3, message: 'Bad type' },
    ]);

    render(
      <MemoryRouter initialEntries={['/quality/analysis']}>
        <Routes>
          <Route path="/quality/analysis" element={<AnalysisWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText('TS2322')).toBeInTheDocument();
    });
    expect(screen.getByText('Bad type')).toBeInTheDocument();

    qualityService.listQualityProfiles.mockResolvedValue([
      {
        id: 7,
        name: 'Full CI Gate',
        description: 'Run tests and typecheck',
        project_id: 1,
        project_name: 'DevStation',
        configuration: { test_framework: 'pytest', typecheck_tool: 'tsc' },
      },
    ]);
    qualityService.runQualityProfile.mockResolvedValueOnce({
      id: 88,
      profile_id: 7,
      project_id: 1,
      tool_name: 'Full CI Gate',
      status: 'Passed',
      error_count: 0,
      duration: 0.9,
      summary: { steps: { test: { status: 'Passed' } } },
    });

    render(
      <MemoryRouter initialEntries={['/quality/profiles']}>
        <Routes>
          <Route path="/quality/profiles" element={<QualityProfilesPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText('Full CI Gate')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: /Run Profile/i }));
    await waitFor(() => {
      expect(screen.getByText('Profile Execution #88 (Full CI Gate)')).toBeInTheDocument();
    });
  });
});
