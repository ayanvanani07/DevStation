import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ComposePage } from '../pages/Docker/Compose';
import { ContainerDetailPage } from '../pages/Docker/ContainerDetail';
import { ContainersPage } from '../pages/Docker/Containers';
import { DockerDashboardPage } from '../pages/Docker/DockerDashboard';
import { ImagesPage } from '../pages/Docker/Images';
import { NetworksPage } from '../pages/Docker/Networks';
import { VolumesPage } from '../pages/Docker/Volumes';
import * as dockerService from '../services/dockerService';

vi.mock('../services/dockerService');

const SAMPLE_STATUS = {
  cli_available: true,
  cli_version: '29.6.1',
  executable_path: 'C:\\Program Files\\Docker\\Docker\\resources\\bin\\docker.EXE',
  compose_available: true,
  compose_version: '2.33.0',
  daemon_running: true,
  engine_status: 'running',
  engine_version: '29.6.1',
  active_context: 'desktop-linux',
  operating_system: 'Docker Desktop',
  storage_driver: 'overlay2',
  troubleshooting: null,
};

const SAMPLE_CONTAINER = {
  id: 'abc1234567890',
  short_id: 'abc123456789',
  name: 'api_dev',
  image: 'python:3.13-slim',
  state: 'running',
  status: 'Up 3 minutes',
  ports: ['0.0.0.0:8000->8000/tcp'],
  networks: ['bridge'],
};

describe('Phase 9 Docker & DevOps Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    dockerService.fetchDockerStatus.mockResolvedValue(SAMPLE_STATUS);
    dockerService.fetchDockerContexts.mockResolvedValue([
      { name: 'desktop-linux', docker_endpoint: 'npipe://...', current: true },
      { name: 'default', docker_endpoint: 'npipe://default', current: false },
    ]);
    dockerService.fetchDockerActivity.mockResolvedValue([]);
    dockerService.fetchContainers.mockResolvedValue([SAMPLE_CONTAINER]);
    dockerService.fetchDockerImages.mockResolvedValue([
      { id: 'sha256:1122', short_id: '1122', repository: 'python', tag: '3.13-slim', size: '130MB', created_since: '2w' },
    ]);
    dockerService.fetchDockerVolumes.mockResolvedValue([
      { name: 'pgdata', driver: 'local', mountpoint: '/var/lib/docker/volumes/pgdata/_data' },
    ]);
    dockerService.fetchDockerNetworks.mockResolvedValue([
      { id: 'net123', short_id: 'net123', name: 'bridge', driver: 'bridge', scope: 'local' },
    ]);
    dockerService.inspectContainer.mockResolvedValue({
      ...SAMPLE_CONTAINER,
      running: true,
      paused: false,
      restart_count: 0,
      mounts: [],
      networks: { bridge: { ip_address: '172.17.0.2' } },
      env: [{ key: 'SECRET_KEY', value: '••••••••', is_sensitive: true }],
    });
    dockerService.fetchContainerLogs.mockResolvedValue({ lines: ['Server listening on 8000'] });
    dockerService.fetchContainerStats.mockResolvedValue({
      available: true,
      cpu_percent: '1.5%',
      mem_usage: '48MiB / 2GiB',
      net_io: '1kB / 2kB',
      block_io: '0B / 0B',
    });
  });

  it('renders DockerDashboard with Engine status, counts, and context switch confirmation', async () => {
    dockerService.switchDockerContext.mockResolvedValueOnce({ switched: true });

    render(
      <MemoryRouter initialEntries={['/docker']}>
        <Routes>
          <Route path="/docker" element={<DockerDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('running')).toBeInTheDocument();
    });
    expect(screen.getAllByText('29.6.1').length).toBeGreaterThan(0);

    fireEvent.click(screen.getByRole('button', { name: 'Use' }));
    expect(screen.getByText('Switch Active Docker Context')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Switch Context' }));

    await waitFor(() => {
      expect(dockerService.switchDockerContext).toHaveBeenCalledWith('default', true);
    });
  });

  it('renders Containers list and requires force-remove confirmation for running containers', async () => {
    dockerService.removeContainer.mockResolvedValueOnce({ success: true });

    render(
      <MemoryRouter initialEntries={['/docker/containers']}>
        <Routes>
          <Route path="/docker/containers" element={<ContainersPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('api_dev')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Remove api_dev'));
    expect(screen.getByText('Force-Remove Running Container')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Force Remove' }));

    await waitFor(() => {
      expect(dockerService.removeContainer).toHaveBeenCalledWith('abc1234567890', {
        force: true,
        confirmRemove: true,
      });
    });
  });

  it('renders ContainerDetail stats, masked env, logs, and in-container exec terminal', async () => {
    dockerService.execInContainer.mockResolvedValueOnce({
      exit_code: 0,
      shell: '/bin/sh',
      stdout: 'README.md',
      stderr: '',
    });

    render(
      <MemoryRouter initialEntries={['/docker/containers/abc1234567890']}>
        <Routes>
          <Route path="/docker/containers/:containerId" element={<ContainerDetailPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('1.5%')).toBeInTheDocument();
    });
    expect(screen.getByText('••••••••')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Logs/i }));
    expect(screen.getByText('Server listening on 8000')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /Container Terminal/i }));
    fireEvent.change(screen.getByLabelText('Container command'), { target: { value: 'ls' } });
    fireEvent.click(screen.getByRole('button', { name: 'Execute' }));

    await waitFor(() => {
      expect(screen.getByText('README.md')).toBeInTheDocument();
    });
  });

  it('renders Images, Volumes (data-loss confirm), Networks, and Compose confirmation workflow', async () => {
    dockerService.removeDockerVolume.mockResolvedValueOnce({ removed: true });
    dockerService.inspectDockerVolume.mockResolvedValueOnce({
      name: 'pgdata',
      driver: 'local',
      associated_containers: [],
    });

    render(
      <MemoryRouter initialEntries={['/docker/volumes']}>
        <Routes>
          <Route path="/docker/volumes" element={<VolumesPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('pgdata')).toBeInTheDocument();
    });

    fireEvent.click(screen.getByLabelText('Remove volume pgdata'));
    expect(screen.getByText('Permanently Delete Volume')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: 'Confirm Permanent Deletion' }));
    await waitFor(() => {
      expect(dockerService.removeDockerVolume).toHaveBeenCalledWith('pgdata', {
        confirmPermanentDataLoss: true,
      });
    });

    // Images & Networks render cleanly
    render(
      <MemoryRouter initialEntries={['/docker/images']}>
        <Routes>
          <Route path="/docker/images" element={<ImagesPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getByText('python')).toBeInTheDocument();
    });

    render(
      <MemoryRouter initialEntries={['/docker/networks']}>
        <Routes>
          <Route path="/docker/networks" element={<NetworksPage />} />
        </Routes>
      </MemoryRouter>
    );
    await waitFor(() => {
      expect(screen.getAllByText('bridge').length).toBeGreaterThan(0);
    });

    // Compose error & project inspection + up confirmation
    dockerService.fetchComposeProjects.mockResolvedValueOnce([
      {
        project_id: 2,
        project_name: 'DevStack',
        project_path: 'D:\\Projects\\DevStack',
        compose_file: 'D:\\Projects\\DevStack\\compose.yml',
      },
    ]);
    dockerService.inspectComposeProject.mockResolvedValueOnce({
      project_id: 2,
      project_name: 'DevStack',
      project_path: 'D:\\Projects\\DevStack',
      compose_file: 'D:\\Projects\\DevStack\\compose.yml',
      compose_name: 'devstack',
      services: [{ name: 'api', image: 'node:22', state: 'running', ports: ['3000:3000'] }],
    });

    render(
      <MemoryRouter initialEntries={['/docker/compose']}>
        <Routes>
          <Route path="/docker/compose" element={<ComposePage />} />
          <Route path="/docker/compose/:projectId" element={<ComposePage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('DevStack')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Inspect' }));
    await waitFor(() => {
      expect(screen.getByText('api')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Up' }));
    expect(screen.getByText('Confirm docker compose up')).toBeInTheDocument();
  });
});
