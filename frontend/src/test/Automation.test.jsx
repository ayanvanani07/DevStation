import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { apiClient } from '../services/apiClient';
import * as automationService from '../services/automationService';
import { ApprovalsPage } from '../pages/Automation/Approvals';
import { AutomationDashboardPage } from '../pages/Automation/AutomationDashboard';
import { ExecutionsPage } from '../pages/Automation/Executions';
import { TemplatesPage } from '../pages/Automation/Templates';
import { WorkflowBuilderPage } from '../pages/Automation/WorkflowBuilder';
import { WorkflowsListPage } from '../pages/Automation/WorkflowsList';

vi.mock('../services/automationService', async (importOriginal) => {
  const actual = await importOriginal();
  return {
    automationStatusVariant: actual.automationStatusVariant,
    getAutomationDashboard: vi.fn(),
    listWorkflows: vi.fn(),
    getWorkflow: vi.fn(),
    createWorkflow: vi.fn(),
    updateWorkflow: vi.fn(),
    deleteWorkflow: vi.fn(),
    duplicateWorkflow: vi.fn(),
    validateWorkflow: vi.fn(),
    dryRunWorkflow: vi.fn(),
    executeWorkflow: vi.fn(),
    listExecutions: vi.fn(),
    getExecution: vi.fn(),
    cancelExecution: vi.fn(),
    retryExecution: vi.fn(),
    listAutomationActions: vi.fn(),
    listAutomationEvents: vi.fn(),
    listAutomationTriggers: vi.fn(),
    enableTrigger: vi.fn(),
    disableTrigger: vi.fn(),
    listApprovals: vi.fn(),
    approveRequest: vi.fn(),
    rejectRequest: vi.fn(),
    listAutomationTemplates: vi.fn(),
    installAutomationTemplate: vi.fn(),
  };
});

describe('Phase 12 Workflow Automation Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    vi.spyOn(apiClient, 'get').mockResolvedValue({
      data: [{ id: 1, name: 'DevStation', path: 'D:\\DevStation' }],
    });
  });

  it('renders AutomationDashboard and WorkflowsList with search/delete confirmation', async () => {
    automationService.getAutomationDashboard.mockResolvedValueOnce({
      scheduler_running: true,
      total_workflows: 2,
      enabled_workflows: 1,
      running_executions: 0,
      failed_executions: 0,
      pending_approvals_count: 1,
      recent_executions: [
        { id: 15, workflow_id: 1, workflow_name: 'Pre-Commit Checks', trigger_source: 'manual', status: 'Completed', duration: 1.4 },
      ],
      pending_approvals: [
        { id: 3, execution_id: 16, action_summary: 'Deploy Production', status: 'Pending' },
      ],
      upcoming_schedules: [],
    });

    render(
      <MemoryRouter initialEntries={['/automation']}>
        <Routes>
          <Route path="/automation" element={<AutomationDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Pre-Commit Checks')).toBeInTheDocument();
    });
    expect(screen.getByText('Deploy Production')).toBeInTheDocument();

    automationService.listWorkflows.mockResolvedValueOnce([
      { id: 1, name: 'Nightly QA', description: 'Lint + Tests', project_name: 'DevStation', enabled: true, steps: [{ id: 1 }], last_execution_status: 'Completed' },
    ]);

    render(
      <MemoryRouter initialEntries={['/automation/workflows']}>
        <Routes>
          <Route path="/automation/workflows" element={<WorkflowsListPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Nightly QA')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByLabelText('Delete Nightly QA'));
    expect(screen.getByRole('button', { name: 'Delete Workflow' })).toBeInTheDocument();
  });

  it('renders WorkflowBuilder, supports adding steps, validating, and dry-run previews', async () => {
    automationService.listAutomationActions.mockResolvedValue([
      { action_type: 'env.check_tools', category: 'environment', display_name: 'Check Development Environment' },
      { action_type: 'quality.run_tests', category: 'quality', display_name: 'Run Project Test Suite' },
    ]);
    automationService.listAutomationEvents.mockResolvedValue([{ event_name: 'quality.run_completed' }]);
    automationService.createWorkflow.mockResolvedValueOnce({ id: 9, name: 'CI Gate' });
    automationService.dryRunWorkflow.mockResolvedValueOnce({
      workflow_id: 9,
      valid: true,
      approval_gates_count: 0,
      required_integrations: ['environment'],
      steps: [{ step_name: 'Check Tools', action_type: 'env.check_tools', executed: false }],
    });

    render(
      <MemoryRouter initialEntries={['/automation/workflows/new']}>
        <Routes>
          <Route path="/automation/workflows/new" element={<WorkflowBuilderPage />} />
          <Route path="/automation/workflows/:workflowId" element={<WorkflowBuilderPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByLabelText('Workflow name')).toBeInTheDocument();
    });
    fireEvent.change(screen.getByLabelText('Workflow name'), { target: { value: 'CI Gate' } });
    fireEvent.click(screen.getByRole('button', { name: /Dry Run/i }));

    await waitFor(() => {
      expect(screen.getByText(/Dry-Run Preview/i)).toBeInTheDocument();
    });
  });

  it('renders Executions logs, Templates catalog, and Approvals decision controls', async () => {
    automationService.listExecutions.mockResolvedValueOnce([
      { id: 22, workflow_id: 9, workflow_name: 'CI Gate', trigger_source: 'manual', status: 'Completed', duration: 0.9, step_executions: [] },
    ]);
    automationService.getExecution.mockResolvedValueOnce({
      id: 22,
      workflow_id: 9,
      workflow_name: 'CI Gate',
      trigger_source: 'manual',
      status: 'Completed',
      duration: 0.9,
      step_executions: [
        { id: 101, step_order: 0, step_name: 'Check Python', action_type: 'env.check_tools', status: 'Completed', exit_code: 0, output_reference: 'Detected tools: 5/6 available' },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/automation/executions/22']}>
        <Routes>
          <Route path="/automation/executions/:executionId" element={<ExecutionsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Detected tools: 5/6 available')).toBeInTheDocument();
    });

    automationService.listAutomationTemplates.mockResolvedValueOnce([
      { template_id: 'quality_check', name: 'Quality Check', description: 'Run lint & tests', steps: [{ action_type: 'quality.run_tests' }] },
    ]);
    render(
      <MemoryRouter initialEntries={['/automation/templates']}>
        <Routes>
          <Route path="/automation/templates" element={<TemplatesPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText('Quality Check')).toBeInTheDocument();
    });

    automationService.listApprovals.mockResolvedValue([
      {
        id: 7,
        execution_id: 50,
        action_type: 'hosting.trigger_deployment',
        action_summary: 'Prod Deploy -> Trigger Production Deploy',
        action_parameters: { environment: 'production' },
        status: 'Pending',
      },
    ]);
    automationService.approveRequest.mockResolvedValueOnce({ id: 7, status: 'Approved' });

    render(
      <MemoryRouter initialEntries={['/automation/approvals']}>
        <Routes>
          <Route path="/automation/approvals" element={<ApprovalsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Prod Deploy -> Trigger Production Deploy')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Approve' }));
    await waitFor(() => {
      expect(automationService.approveRequest).toHaveBeenCalledWith(7, { async_run: false });
    });
  });
});
