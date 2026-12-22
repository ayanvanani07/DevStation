import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DeploymentDetailPage } from '../pages/Hosting/DeploymentDetail';
import { DeploymentsPage } from '../pages/Hosting/Deployments';
import { HostedProjectDetailPage } from '../pages/Hosting/HostedProjectDetail';
import { HostedProjectsPage } from '../pages/Hosting/HostedProjects';
import { HostingDashboardPage } from '../pages/Hosting/HostingDashboard';
import { HostingProvidersPage } from '../pages/Hosting/HostingProviders';
import * as hostingService from '../services/hostingService';
import * as projectService from '../services/projectService';

vi.mock('../services/hostingService');
vi.mock('../services/projectService');

const VERCEL_CAPS = {
  provider: 'vercel',
  display_name: 'Vercel',
  token_help: 'Create token in Vercel settings.',
  required_scopes: 'Projects, Deployments',
  can_trigger_deployment: true,
  can_deploy_branch: true,
  can_cancel_deployment: true,
  can_view_logs: true,
  can_edit_config: true,
  can_manage_env_vars: true,
  editable_config_fields: ['build_command', 'output_directory'],
  supported_environments: ['production', 'preview'],
};

const GH_CAPS = {
  provider: 'github_pages',
  display_name: 'GitHub Pages',
  token_help: 'Create PAT.',
  required_scopes: 'repo',
  can_trigger_deployment: true,
  can_deploy_branch: false,
  can_cancel_deployment: false,
  can_view_logs: false,
  can_edit_config: true,
  can_manage_env_vars: false,
  editable_config_fields: ['production_branch'],
  supported_environments: ['production'],
};

const SAMPLE_CONN = {
  id: 1,
  provider: 'vercel',
  name: 'Personal Vercel',
  account_id: 'usr_1',
  account_name: 'dev_ayan',
  account_metadata: {},
  has_token: true,
  connection_status: 'connected',
  last_error: null,
  connected_at: '2026-12-22T04:00:00Z',
  last_synced_at: '2026-12-22T04:10:00Z',
  project_count: 1,
  capabilities: VERCEL_CAPS,
  created_at: '2026-12-22T04:00:00Z',
  updated_at: '2026-12-22T04:10:00Z',
};

const SAMPLE_DEPLOY = {
  id: 10,
  hosted_project_id: 5,
  hosted_project_name: 'devstation-web',
  provider: 'vercel',
  provider_deployment_id: 'dpl_abc',
  branch: 'main',
  commit_reference: 'abc1234',
  environment: 'production',
  deployment_status: 'Ready',
  provider_status: 'READY',
  deployment_url: 'https://devstation.vercel.app',
  trigger_type: 'manual',
  started_at: '2026-12-22T04:05:00Z',
  completed_at: '2026-12-22T04:06:00Z',
  last_synced_at: '2026-12-22T04:10:00Z',
  created_at: '2026-12-22T04:05:00Z',
};

const SAMPLE_PROJECT = {
  id: 5,
  hosting_connection_id: 1,
  connection_name: 'Personal Vercel',
  provider: 'vercel',
  local_project_id: null,
  local_project_name: null,
  provider_project_id: 'prj_1',
  name: 'devstation-web',
  repository_url: 'https://github.com/ayanvanani07/DevStation',
  production_url: 'https://devstation.vercel.app',
  framework: 'vite',
  production_branch: 'main',
  configuration_metadata: { build_command: 'npm run build', output_directory: 'dist' },
  last_synced_at: '2026-12-22T04:10:00Z',
  latest_deployment: SAMPLE_DEPLOY,
  capabilities: VERCEL_CAPS,
  created_at: '2026-12-22T04:00:00Z',
  updated_at: '2026-12-22T04:10:00Z',
};

describe('Phase 8 Hosting & Deployment Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    hostingService.fetchSupportedProviders.mockResolvedValue([VERCEL_CAPS, GH_CAPS]);
    hostingService.fetchHostingConnections.mockResolvedValue([SAMPLE_CONN]);
    hostingService.fetchHostedProjects.mockResolvedValue([SAMPLE_PROJECT]);
    hostingService.fetchHostedProject.mockResolvedValue(SAMPLE_PROJECT);
    hostingService.fetchDeployments.mockResolvedValue([SAMPLE_DEPLOY]);
    hostingService.fetchDeploymentDetail.mockResolvedValue({
      ...SAMPLE_DEPLOY,
      capabilities: VERCEL_CAPS,
      log_summary: 'Build completed cleanly.',
    });
    hostingService.fetchHostingActivity.mockResolvedValue([
      {
        id: 1,
        action: 'hosting.deployment_triggered',
        message: 'Triggered deployment for devstation-web',
        created_at: '2026-12-22T04:05:00Z',
      },
    ]);
    projectService.fetchProjects.mockResolvedValue([]);
  });

  it('renders HostingDashboard with real stats, provider health, deployments, and activity', async () => {
    render(
      <MemoryRouter initialEntries={['/hosting']}>
        <Routes>
          <Route path="/hosting" element={<HostingDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Personal Vercel')).toBeInTheDocument();
    });
    expect(screen.getByText('1 / 1')).toBeInTheDocument();
    expect(screen.getByText('devstation-web')).toBeInTheDocument();
    expect(screen.getByText('Ready')).toBeInTheDocument();
  });

  it('renders HostingProviders and supports connecting a new account', async () => {
    hostingService.createHostingConnection.mockResolvedValueOnce(SAMPLE_CONN);

    render(
      <MemoryRouter initialEntries={['/hosting/providers']}>
        <Routes>
          <Route path="/hosting/providers" element={<HostingProvidersPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Personal Vercel')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Add Provider' }));
    fireEvent.change(screen.getByLabelText('Connection Label'), {
      target: { value: 'Team Vercel' },
    });
    fireEvent.change(screen.getByLabelText(/API Token/i), {
      target: { value: 'vcp_test_token_1234' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Verify & Connect' }));

    await waitFor(() => {
      expect(hostingService.createHostingConnection).toHaveBeenCalledWith({
        provider: 'vercel',
        name: 'Team Vercel',
        api_token: 'vcp_test_token_1234',
        team_id: undefined,
        verify_on_create: true,
      });
    });
  });

  it('requires explicit confirmation before triggering a deployment on HostedProjectsPage', async () => {
    hostingService.triggerProjectDeployment.mockResolvedValueOnce({ ...SAMPLE_DEPLOY, id: 99 });

    render(
      <MemoryRouter initialEntries={['/hosting/projects']}>
        <Routes>
          <Route path="/hosting/projects" element={<HostedProjectsPage />} />
          <Route path="/hosting/deployments/:deploymentId" element={<div>Deploy 99</div>} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('devstation-web')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Deploy' }));
    expect(screen.getByText('Confirm Deployment Trigger')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Confirm & Deploy' }));
    await waitFor(() => {
      expect(hostingService.triggerProjectDeployment).toHaveBeenCalledWith(5, {
        branch: 'main',
        environment: 'production',
        confirm_deploy: true,
      });
    });
  });

  it('handles unsupported provider actions clearly (GitHub Pages env vars & cancel)', async () => {
    hostingService.fetchHostedProject.mockResolvedValueOnce({
      ...SAMPLE_PROJECT,
      provider: 'github_pages',
      capabilities: GH_CAPS,
    });

    render(
      <MemoryRouter initialEntries={['/hosting/projects/5']}>
        <Routes>
          <Route path="/hosting/projects/:projectId" element={<HostedProjectDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('devstation-web')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByRole('button', { name: 'Environment Variables' }));
    expect(
      screen.getByText(/does not support hosting runtime environment variables via REST API/i)
    ).toBeInTheDocument();
  });

  it('renders Deployments list, DeploymentDetail, and error state cleanly', async () => {
    hostingService.fetchDeployments.mockRejectedValueOnce(new Error('Provider rate limit exceeded'));

    render(
      <MemoryRouter initialEntries={['/hosting/deployments']}>
        <Routes>
          <Route path="/hosting/deployments" element={<DeploymentsPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Provider rate limit exceeded')).toBeInTheDocument();
    });

    // Render DeploymentDetailPage cleanly for GitHub Pages (cancel disabled)
    hostingService.fetchDeploymentDetail.mockResolvedValueOnce({
      ...SAMPLE_DEPLOY,
      provider: 'github_pages',
      deployment_status: 'Building',
      capabilities: GH_CAPS,
    });

    render(
      <MemoryRouter initialEntries={['/hosting/deployments/10']}>
        <Routes>
          <Route path="/hosting/deployments/:deploymentId" element={<DeploymentDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByRole('button', { name: 'Cancel Deployment' })).toBeDisabled();
    });
  });
});
