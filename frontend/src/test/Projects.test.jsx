import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { ProjectDetailsPage } from '../pages/Projects/ProjectDetails';
import { ProjectsPage } from '../pages/Projects/Projects';
import * as projectService from '../services/projectService';
import * as workspaceService from '../services/workspaceService';

vi.mock('../services/projectService');
vi.mock('../services/workspaceService');

const SAMPLE_PROJECTS = [
  {
    id: 1,
    name: 'DevStation',
    path: 'D:\\DevStation',
    description: 'Developer command center',
    category: 'desktop',
    primary_technology: 'Node.js',
    detected_technologies: ['Node.js', 'Python'],
    detected_frameworks: ['Electron', 'React', 'FastAPI'],
    package_manager: 'npm, pip',
    tags: ['electron', 'fastapi'],
    has_git: true,
    git_branch: 'main',
    git_remote_url: null,
    is_favorite: true,
    last_opened_at: '2026-12-22T01:00:00Z',
    created_at: '2026-12-22T00:00:00Z',
    updated_at: '2026-12-22T01:00:00Z',
  },
  {
    id: 2,
    name: 'RustCLI',
    path: 'D:\\Code\\rust-cli',
    description: 'Fast file indexer',
    category: 'cli',
    primary_technology: 'Rust',
    detected_technologies: ['Rust'],
    detected_frameworks: [],
    package_manager: 'cargo',
    tags: ['cli'],
    has_git: false,
    git_branch: null,
    git_remote_url: null,
    is_favorite: false,
    last_opened_at: null,
    created_at: '2026-12-22T00:00:00Z',
    updated_at: '2026-12-22T00:30:00Z',
  },
];

describe('Projects Pages', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    workspaceService.fetchWorkspaces.mockResolvedValue([]);
  });

  it('renders projects, supports search and filters, and registers a project', async () => {
    projectService.fetchProjects.mockResolvedValue(SAMPLE_PROJECTS);
    projectService.inspectProjectPath.mockResolvedValue({
      suggested_name: 'new-api',
      path: 'D:\\Code\\new-api',
      primary_technology: 'Python',
      detected_technologies: ['Python'],
      detected_frameworks: ['FastAPI'],
      package_manager: 'pip',
      manifest_files: ['requirements.txt'],
      has_git: true,
      git_branch: 'main',
      git_remote_url: null,
      already_registered: false,
      technology_items: [],
    });
    projectService.createProject.mockResolvedValue({ id: 3, name: 'new-api' });

    render(
      <MemoryRouter initialEntries={['/projects']}>
        <ProjectsPage />
      </MemoryRouter>
    );

    expect(await screen.findAllByText('DevStation')).not.toHaveLength(0);
    expect(screen.getByText('RustCLI')).toBeInTheDocument();

    // Search filters list
    fireEvent.change(screen.getByLabelText('Search projects'), { target: { value: 'Rust' } });
    expect(screen.queryByText('D:\\DevStation')).not.toBeInTheDocument();
    expect(screen.getByText('RustCLI')).toBeInTheDocument();

    // Reset search and filter by technology
    fireEvent.change(screen.getByLabelText('Search projects'), { target: { value: '' } });
    fireEvent.change(screen.getByLabelText('Filter by technology'), {
      target: { value: 'FastAPI' },
    });
    expect(screen.queryByText('RustCLI')).not.toBeInTheDocument();
    expect(screen.getByText('D:\\DevStation')).toBeInTheDocument();

    // Register project modal flow
    fireEvent.click(screen.getByRole('button', { name: /register project/i }));
    fireEvent.change(screen.getByLabelText(/project directory/i), {
      target: { value: 'D:\\Code\\new-api' },
    });
    fireEvent.click(screen.getByRole('button', { name: /inspect/i }));
    await waitFor(() => expect(projectService.inspectProjectPath).toHaveBeenCalled());

    fireEvent.submit(screen.getByRole('dialog').querySelector('form'));
    await waitFor(() => expect(projectService.createProject).toHaveBeenCalledTimes(1));
  });

  it('renders error state when loading projects fails', async () => {
    projectService.fetchProjects.mockRejectedValue(new Error('Agent unavailable'));

    render(
      <MemoryRouter initialEntries={['/projects']}>
        <ProjectsPage />
      </MemoryRouter>
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('Agent unavailable');
  });

  it('renders ProjectDetails tabs including technologies, structure, git, and activity', async () => {
    projectService.fetchProjectDetails.mockResolvedValue({
      ...SAMPLE_PROJECTS[0],
      technologies: [
        { id: 1, name: 'React', category: 'framework', version: '^19.0.0', detection_source: 'package.json' },
      ],
      workspaces: [{ id: 1, name: 'Personal Development', is_default: true }],
      activities: [
        { id: 1, action: 'project.registered', message: 'Registered DevStation', created_at: '2026-12-22T01:00:00Z' },
      ],
      available_editors: [{ id: 'vscode', name: 'Visual Studio Code', executable: 'code' }],
    });
    projectService.fetchProjectGit.mockResolvedValue({
      is_git_repo: true,
      branch: 'main',
      is_dirty: false,
      changed_files_count: 0,
      staged_count: 0,
      untracked_count: 0,
      remotes: [{ name: 'origin', url: 'https://github.com/test/devstation.git' }],
      last_commit: { hash: 'abc1234', short_hash: 'abc1234', message: 'init', author: 'dev', date: '2026-12-22' },
      error: null,
    });
    projectService.fetchProjectStructure.mockResolvedValue({
      project_id: 1,
      current_path: '',
      parent_path: null,
      mode: 'directory',
      entries: [
        { name: 'README.md', relative_path: 'README.md', is_directory: false, size: 120, is_sensitive: false },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/projects/1']}>
        <Routes>
          <Route path="/projects/:projectId" element={<ProjectDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('DevStation')).toBeInTheDocument();
    expect(screen.getByText('Personal Development')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Technologies' }));
    expect(screen.getByText('package.json')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Git Information' }));
    expect(screen.getByText(/abc1234 — init/)).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Project Structure' }));
    expect(await screen.findByText('README.md')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: 'Activity' }));
    expect(screen.getByText('project.registered')).toBeInTheDocument();
  });
});
