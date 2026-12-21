import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { WorkspaceDetailsPage } from '../pages/Workspaces/WorkspaceDetails';
import { WorkspacesPage } from '../pages/Workspaces/Workspaces';
import * as projectService from '../services/projectService';
import * as workspaceService from '../services/workspaceService';

vi.mock('../services/projectService');
vi.mock('../services/workspaceService');

describe('Workspaces Pages', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    projectService.fetchProjects.mockResolvedValue([
      { id: 1, name: 'DevStation', primary_technology: 'Node.js', path: 'D:\\DevStation', has_git: true, git_branch: 'main' },
      { id: 2, name: 'AutoVerse', primary_technology: 'Python', path: 'D:\\AutoVerse', has_git: false },
    ]);
  });

  it('lists workspaces and creates a new workspace', async () => {
    workspaceService.fetchWorkspaces.mockResolvedValue([
      {
        id: 1,
        name: 'Personal Development',
        description: 'Main workspace',
        is_default: true,
        project_count: 1,
        last_used_at: '2026-12-22T01:00:00Z',
      },
    ]);
    workspaceService.createWorkspace.mockResolvedValue({ id: 2, name: 'Learning' });

    render(
      <MemoryRouter initialEntries={['/workspaces']}>
        <WorkspacesPage />
      </MemoryRouter>
    );

    expect(await screen.findByText('Personal Development')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /create workspace/i }));
    fireEvent.change(screen.getByLabelText(/workspace name/i), { target: { value: 'Learning' } });
    fireEvent.submit(screen.getByRole('dialog').querySelector('form'));

    await waitFor(() =>
      expect(workspaceService.createWorkspace).toHaveBeenCalledWith(
        expect.objectContaining({ name: 'Learning' })
      )
    );
  });

  it('manages projects inside WorkspaceDetails (add and remove)', async () => {
    workspaceService.fetchWorkspaceDetails.mockResolvedValue({
      id: 1,
      name: 'Personal Development',
      description: 'Main workspace',
      is_default: true,
      project_count: 1,
      projects: [
        { id: 1, name: 'DevStation', path: 'D:\\DevStation', primary_technology: 'Node.js', has_git: true, git_branch: 'main' },
      ],
    });
    workspaceService.addProjectsToWorkspace.mockResolvedValue({
      id: 1,
      name: 'Personal Development',
      description: 'Main workspace',
      is_default: true,
      project_count: 2,
      projects: [
        { id: 1, name: 'DevStation', path: 'D:\\DevStation', primary_technology: 'Node.js', has_git: true, git_branch: 'main' },
        { id: 2, name: 'AutoVerse', path: 'D:\\AutoVerse', primary_technology: 'Python', has_git: false },
      ],
    });
    workspaceService.removeProjectFromWorkspace.mockResolvedValue({
      id: 1,
      name: 'Personal Development',
      description: 'Main workspace',
      is_default: true,
      project_count: 1,
      projects: [
        { id: 1, name: 'DevStation', path: 'D:\\DevStation', primary_technology: 'Node.js', has_git: true, git_branch: 'main' },
      ],
    });

    render(
      <MemoryRouter initialEntries={['/workspaces/1']}>
        <Routes>
          <Route path="/workspaces/:workspaceId" element={<WorkspaceDetailsPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('DevStation')).toBeInTheDocument();

    fireEvent.change(screen.getByLabelText('Select project to add'), { target: { value: '2' } });
    fireEvent.click(screen.getByRole('button', { name: /add project/i }));

    expect(await screen.findByText('AutoVerse')).toBeInTheDocument();

    const removeButtons = screen.getAllByRole('button', { name: /remove/i });
    fireEvent.click(removeButtons[1]);
    await waitFor(() =>
      expect(workspaceService.removeProjectFromWorkspace).toHaveBeenCalledWith(1, 2)
    );
  });
});
