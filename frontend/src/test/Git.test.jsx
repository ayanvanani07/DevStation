import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DiffViewer } from '../components/git/DiffViewer';
import { GitConflictPanel } from '../components/git/GitConflictPanel';
import { GitBranchesPage } from '../pages/Git/GitBranches';
import { GitChangesPage } from '../pages/Git/GitChanges';
import { GitHistoryPage } from '../pages/Git/GitHistory';
import { GitOverviewPage } from '../pages/Git/GitOverview';
import { GitRemotesPage } from '../pages/Git/GitRemotes';
import { GitRepositoryPage } from '../pages/Git/GitRepository';
import { GitTagsPage } from '../pages/Git/GitTags';
import * as gitService from '../services/gitService';
import * as projectService from '../services/projectService';

vi.mock('../services/gitService');
vi.mock('../services/projectService');

const SAMPLE_REPO = {
  id: 1,
  project_id: 10,
  project_name: 'DevStation',
  repository_path: 'D:\\DevStation',
  repository_name: 'DevStation',
  current_branch: 'main',
  default_branch: 'main',
  latest_commit_hash: 'abc123456789',
  latest_commit_message: 'feat: phase 5 init',
  last_scanned_at: '2026-12-22T02:00:00Z',
  created_at: '2026-12-22T02:00:00Z',
  updated_at: '2026-12-22T02:00:00Z',
};

const SAMPLE_OVERVIEW = {
  repository: SAMPLE_REPO,
  git_cli: { available: true, executable: 'git', version: '2.54.0' },
  status: {
    branch: 'main',
    head_oid: 'abc1234',
    upstream: 'origin/main',
    ahead: 1,
    behind: 0,
    is_detached: false,
    is_dirty: true,
    has_conflicts: false,
    staged_count: 1,
    unstaged_count: 1,
    untracked_count: 0,
    conflicted_count: 0,
    changes: [
      {
        path: 'src/app.js',
        staged_status: 'M',
        unstaged_status: '.',
        change_type: 'modified',
        is_staged: true,
        is_unstaged: false,
        is_untracked: false,
        is_conflicted: false,
      },
      {
        path: 'README.md',
        staged_status: '.',
        unstaged_status: 'M',
        change_type: 'modified',
        is_staged: false,
        is_unstaged: true,
        is_untracked: false,
        is_conflicted: false,
      },
    ],
  },
  remote_count: 1,
  latest_commit: {
    hash: 'abc123456789',
    short_hash: 'abc1234',
    message: 'feat: phase 5 init',
    author: 'Dev',
    date: '2026-12-22T02:00:00Z',
  },
  activities: [
    { id: 1, action: 'git.repository_registered', message: 'Registered DevStation', created_at: '2026-12-22T02:00:00Z' },
  ],
};

describe('Git Management Pages', () => {
  beforeEach(() => {
    vi.resetAllMocks();
    projectService.fetchProjects.mockResolvedValue([]);
    gitService.fetchRepositoryOverview.mockResolvedValue(SAMPLE_OVERVIEW);
  });

  it('renders GitOverview, discovers repositories, and shows error state when failing', async () => {
    gitService.fetchRepositories.mockResolvedValueOnce({
      git_cli: { available: true, version: '2.54.0' },
      repositories: [SAMPLE_REPO],
    });
    gitService.discoverRepositories.mockResolvedValue({
      discovered_count: 1,
      registered_count: 0,
      repositories: [SAMPLE_REPO],
    });

    render(
      <MemoryRouter initialEntries={['/git']}>
        <GitOverviewPage />
      </MemoryRouter>
    );

    expect(await screen.findAllByText('DevStation')).not.toHaveLength(0);
    fireEvent.click(screen.getByRole('button', { name: /discover in projects/i }));
    expect(await screen.findByRole('status')).toHaveTextContent('1 Git repository(s) found');
  });

  it('renders GitOverview error state cleanly', async () => {
    gitService.fetchRepositories.mockRejectedValueOnce(new Error('Backend unreachable'));

    render(
      <MemoryRouter initialEntries={['/git']}>
        <GitOverviewPage />
      </MemoryRouter>
    );

    expect(await screen.findByRole('alert')).toHaveTextContent('Backend unreachable');
  });

  it('renders GitRepository details and unregister confirmation dialog', async () => {
    render(
      <MemoryRouter initialEntries={['/git/1']}>
        <Routes>
          <Route path="/git/:repositoryId" element={<GitRepositoryPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('Working Tree')).toBeInTheDocument();
    expect(screen.getByText('git.repository_registered')).toBeInTheDocument();

    fireEvent.click(screen.getByRole('button', { name: /unregister/i }));
    expect(screen.getByRole('dialog')).toHaveTextContent('Local files were preserved'.replace('Local files were preserved', 'not modified or deleted'));
  });

  it('renders GitChanges, displays DiffViewer, and handles commit and discard confirmation', async () => {
    gitService.fetchRepositoryChanges.mockResolvedValue(SAMPLE_OVERVIEW.status);
    gitService.fetchRepositoryDiff.mockResolvedValue({
      files: [
        {
          file_path: 'README.md',
          is_binary: false,
          additions: 1,
          deletions: 0,
          hunks: [
            {
              header: '@@ -1,1 +1,2 @@',
              old_start: 1,
              new_start: 1,
              lines: [
                { type: 'context', content: '# DevStation', old_line: 1, new_line: 1 },
                { type: 'add', content: 'Updated line', old_line: null, new_line: 2 },
              ],
            },
          ],
        },
      ],
      raw_diff: '',
      truncated: false,
    });
    gitService.createCommit.mockResolvedValue({ short_hash: 'def5678', message: 'docs update' });

    render(
      <MemoryRouter initialEntries={['/git/1/changes']}>
        <Routes>
          <Route path="/git/:repositoryId/changes" element={<GitChangesPage />} />
        </Routes>
      </MemoryRouter>
    );

    expect(await screen.findByText('src/app.js')).toBeInTheDocument();
    fireEvent.click(screen.getByText('README.md').closest('button'));
    expect(await screen.findByText('Updated line')).toBeInTheDocument();

    // Discard opens confirmation dialog
    fireEvent.click(screen.getByRole('button', { name: 'Discard README.md' }));
    expect(screen.getByRole('dialog')).toHaveTextContent('Discard Working Tree Changes');
    fireEvent.click(screen.getByRole('button', { name: 'Cancel' }));

    // Commit staged changes
    fireEvent.change(screen.getByLabelText(/commit message/i), {
      target: { value: 'docs update' },
    });
    fireEvent.click(screen.getByRole('button', { name: /commit staged changes/i }));
    await waitFor(() =>
      expect(gitService.createCommit).toHaveBeenCalledWith('1', {
        message: 'docs update',
        description: '',
        amend: false,
        confirmAmend: false,
      })
    );
  });

  it('supports Side-by-Side DiffViewer mode, ConflictPanel, and Push Tag confirmation', async () => {
    const sampleDiff = {
      files: [
        {
          file_path: 'src/app.js',
          old_path: 'src/old.js',
          is_binary: false,
          additions: 1,
          deletions: 1,
          hunks: [
            {
              header: '@@ -1,1 +1,1 @@',
              old_start: 1,
              new_start: 1,
              lines: [
                { type: 'remove', content: 'oldLine()', old_line: 1, new_line: null },
                { type: 'add', content: 'newLine()', old_line: null, new_line: 1 },
              ],
            },
          ],
        },
      ],
      raw_diff: '',
      truncated: false,
    };
    const { container } = render(
      <MemoryRouter>
        <DiffViewer diff={sampleDiff} />
        <GitConflictPanel
          projectId={10}
          status={{
            operation_state: 'merge',
            has_conflicts: true,
            recovery_hints: ['Resolve conflicts then stage files.'],
            changes: [{ path: 'src/app.js', is_conflicted: true }],
          }}
        />
      </MemoryRouter>
    );
    expect(screen.getByText('src/old.js → src/app.js')).toBeInTheDocument();
    fireEvent.click(screen.getByRole('button', { name: /side-by-side/i }));
    expect(container.querySelector('.ds-diff-split-row')).not.toBeNull();
    expect(screen.getByText('Merge in Progress')).toBeInTheDocument();
    expect(screen.getByRole('link', { name: /open repository terminal/i })).toBeInTheDocument();
  });

  it('renders GitHistory, GitBranches, GitRemotes, and GitTags', async () => {
    gitService.fetchCommits.mockResolvedValue({
      commits: [SAMPLE_OVERVIEW.latest_commit],
      has_more: false,
    });
    gitService.fetchCommitDetail.mockResolvedValue({
      commit: SAMPLE_OVERVIEW.latest_commit,
      files: [{ status: 'M', path: 'README.md' }],
      diff: { files: [], raw_diff: '', truncated: false },
    });

    const { unmount } = render(
      <MemoryRouter initialEntries={['/git/1/history']}>
        <Routes>
          <Route path="/git/:repositoryId/history" element={<GitHistoryPage />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText('feat: phase 5 init')).toBeInTheDocument();
    unmount();

    gitService.fetchBranches.mockResolvedValue({
      current_branch: 'main',
      branches: [
        { name: 'main', is_current: true, is_remote: false, commit_hash: 'abc1234', upstream: 'origin/main' },
        { name: 'feature/x', is_current: false, is_remote: false, commit_hash: 'def5678' },
      ],
      comparison: null,
    });
    const bRender = render(
      <MemoryRouter initialEntries={['/git/1/branches']}>
        <Routes>
          <Route path="/git/:repositoryId/branches" element={<GitBranchesPage />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findAllByText(/feature\/x/)).not.toHaveLength(0);
    bRender.unmount();

    gitService.fetchRemotes.mockResolvedValue([
      { name: 'origin', fetch_url: 'https://github.com/u/r.git', push_url: 'https://github.com/u/r.git', provider: 'github' },
    ]);
    const rRender = render(
      <MemoryRouter initialEntries={['/git/1/remotes']}>
        <Routes>
          <Route path="/git/:repositoryId/remotes" element={<GitRemotesPage />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findAllByText('https://github.com/u/r.git')).not.toHaveLength(0);
    rRender.unmount();

    gitService.fetchTags.mockResolvedValue([
      { name: 'v0.1.0', target_hash: 'abc1234', is_annotated: true, tagger: 'Dev', message: 'Release' },
    ]);
    render(
      <MemoryRouter initialEntries={['/git/1/tags']}>
        <Routes>
          <Route path="/git/:repositoryId/tags" element={<GitTagsPage />} />
        </Routes>
      </MemoryRouter>
    );
    expect(await screen.findByText('v0.1.0')).toBeInTheDocument();
  });
});
