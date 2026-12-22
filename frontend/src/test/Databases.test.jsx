import { fireEvent, render, screen, waitFor } from '@testing-library/react';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { beforeEach, describe, expect, it, vi } from 'vitest';
import { DatabasesDashboardPage } from '../pages/Databases/DatabasesDashboard';
import { DatabaseWorkspacePage } from '../pages/Databases/DatabaseWorkspace';
import * as databaseService from '../services/databaseService';

vi.mock('../services/databaseService');

const SAMPLE_CONN = {
  id: 1,
  name: 'Local Sample SQLite',
  database_type: 'sqlite',
  host: null,
  port: null,
  database_name: 'sample.db',
  username: null,
  sqlite_file_path: 'D:\\Projects\\sample.db',
  has_password: false,
  ssl_configuration: {},
  is_read_only: false,
  status: 'connected',
  server_version: 'SQLite 3.46.1',
  last_error: null,
  last_connected_at: '2026-12-22T03:00:00Z',
  created_at: '2026-12-22T03:00:00Z',
  updated_at: '2026-12-22T03:00:00Z',
};

const SAMPLE_DRIVERS = [
  { database_type: 'sqlite', available: true, driver_version: 'sqlite3 (3.46.1)', install_hint: null },
  { database_type: 'postgresql', available: true, driver_version: 'psycopg (3.3.10)', install_hint: null },
  { database_type: 'mysql', available: true, driver_version: 'pymysql (1.2.4)', install_hint: null },
];

const SAMPLE_SAVED_QUERY = {
  id: 7,
  name: 'All Employees',
  description: 'Fetch employees table',
  query_text: 'SELECT id, full_name FROM employees ORDER BY id ASC;',
  connection_id: 1,
  connection_name: 'Local Sample SQLite',
  folder_name: 'HR',
  created_at: '2026-12-22T03:00:00Z',
  updated_at: '2026-12-22T03:00:00Z',
};

describe('Phase 7 Database Management Pages', () => {
  beforeEach(() => {
    vi.clearAllMocks();
    databaseService.fetchDatabaseDrivers.mockResolvedValue(SAMPLE_DRIVERS);
    databaseService.fetchDatabaseConnections.mockResolvedValue([SAMPLE_CONN]);
    databaseService.fetchDatabaseConnection.mockResolvedValue(SAMPLE_CONN);
    databaseService.connectDatabase.mockResolvedValue(SAMPLE_CONN);
    databaseService.testDatabaseConnection.mockResolvedValue({
      success: true,
      database_type: 'sqlite',
      server_version: 'SQLite 3.46.1',
      latency_ms: 1.5,
      read_only: false,
      message: 'Connection verified successfully.',
    });
    databaseService.createDatabaseConnection.mockResolvedValue({
      ...SAMPLE_CONN,
      id: 2,
      name: 'Analytics DB',
    });
    databaseService.fetchDatabaseSchemas.mockResolvedValue([
      { name: 'main', table_count: 1, view_count: 0, is_default: true },
    ]);
    databaseService.fetchDatabaseTables.mockResolvedValue([
      { schema: 'main', name: 'employees', table_type: 'table', row_count: 2 },
    ]);
    databaseService.inspectDatabaseTable.mockResolvedValue({
      schema: 'main',
      name: 'employees',
      table_type: 'table',
      row_count: 2,
      columns: [
        {
          name: 'id',
          data_type: 'INTEGER',
          nullable: false,
          default_value: null,
          is_primary_key: true,
          is_foreign_key: false,
          references: null,
        },
        {
          name: 'full_name',
          data_type: 'TEXT',
          nullable: false,
          default_value: null,
          is_primary_key: false,
          is_foreign_key: false,
          references: null,
        },
      ],
      primary_keys: ['id'],
      foreign_keys: [],
      indexes: [],
      constraints: [],
      ddl: 'CREATE TABLE employees (id INTEGER PRIMARY KEY, full_name TEXT);',
    });
    databaseService.fetchSavedQueries.mockResolvedValue([SAMPLE_SAVED_QUERY]);
    databaseService.fetchDatabaseHistory.mockResolvedValue([
      {
        id: 12,
        connection_id: 1,
        connection_name: 'Local Sample SQLite',
        query_text: 'SELECT * FROM employees;',
        execution_status: 'success',
        execution_duration: 3.1,
        returned_row_count: 2,
        error_summary: null,
        executed_at: '2026-12-22T03:10:00Z',
      },
    ]);
  });

  it('renders DatabasesDashboard, tests and adds a connection, and renders errors cleanly', async () => {
    render(
      <MemoryRouter initialEntries={['/databases']}>
        <Routes>
          <Route path="/databases" element={<DatabasesDashboardPage />} />
          <Route path="/databases/:connectionId" element={<div>Workspace</div>} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getAllByText('Local Sample SQLite').length).toBeGreaterThan(0);
    });
    expect(screen.getByText('psycopg (3.3.10)')).toBeInTheDocument();

    // Open Add Connection modal and test connection before saving
    fireEvent.click(screen.getByRole('button', { name: 'Add Connection' }));
    fireEvent.change(screen.getByLabelText('Connection Name'), {
      target: { value: 'Analytics DB' },
    });
    fireEvent.change(screen.getByLabelText('SQLite File Path'), {
      target: { value: 'D:\\Projects\\analytics.db' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Test Connection' }));

    await waitFor(() => {
      expect(screen.getByText('Connection verified successfully.')).toBeInTheDocument();
    });

    fireEvent.click(screen.getAllByRole('button', { name: 'Add Connection' }).pop());
    await waitFor(() => {
      expect(databaseService.createDatabaseConnection).toHaveBeenCalledWith({
        name: 'Analytics DB',
        database_type: 'sqlite',
        sqlite_file_path: 'D:\\Projects\\analytics.db',
        is_read_only: false,
      });
    });
  });

  it('renders error alert when dashboard fails to load connections', async () => {
    databaseService.fetchDatabaseConnections.mockRejectedValueOnce(new Error('Agent unavailable'));

    render(
      <MemoryRouter initialEntries={['/databases']}>
        <Routes>
          <Route path="/databases" element={<DatabasesDashboardPage />} />
        </Routes>
      </MemoryRouter>
    );

    await waitFor(() => {
      expect(screen.getByText('Agent unavailable')).toBeInTheDocument();
    });
  });

  it('explores tables, loads saved queries without auto-executing, executes SQL, and confirms destructive queries', async () => {
    databaseService.executeDatabaseQuery
      .mockResolvedValueOnce({
        connection_id: 1,
        status: 'success',
        primary_verb: 'SELECT',
        has_result_set: true,
        columns: [
          { name: 'id', data_type: null },
          { name: 'full_name', data_type: null },
        ],
        rows: [
          [1, 'Ada Lovelace'],
          [2, null],
        ],
        total_rows: 2,
        page: 1,
        page_size: 100,
        total_pages: 1,
        affected_rows: null,
        truncated: false,
        duration_ms: 2.4,
        history_id: 101,
      })
      .mockRejectedValueOnce(
        Object.assign(new Error('DROP statement requires confirmation.'), {
          requiresConfirmation: true,
          primaryVerb: 'DROP',
        })
      )
      .mockResolvedValueOnce({
        connection_id: 1,
        status: 'success',
        primary_verb: 'DROP',
        has_result_set: false,
        columns: [],
        rows: [],
        total_rows: 0,
        page: 1,
        page_size: 100,
        total_pages: 1,
        affected_rows: 0,
        truncated: false,
        duration_ms: 1.9,
        history_id: 102,
      });

    render(
      <MemoryRouter initialEntries={['/databases/1/query']}>
        <Routes>
          <Route path="/databases/:connectionId" element={<DatabaseWorkspacePage />} />
          <Route path="/databases/:connectionId/query" element={<DatabaseWorkspacePage />} />
        </Routes>
      </MemoryRouter>
    );

    // Table explorer loads
    await waitFor(() => {
      expect(screen.getByText('employees')).toBeInTheDocument();
    });

    // Click saved query -> loads SQL into editor, must NOT execute automatically
    fireEvent.click(screen.getByText('All Employees'));
    expect(databaseService.executeDatabaseQuery).not.toHaveBeenCalled();

    // Execute query and check rows & NULL rendering
    fireEvent.click(screen.getByRole('button', { name: 'Execute' }));
    await waitFor(() => {
      expect(screen.getByText('Ada Lovelace')).toBeInTheDocument();
      expect(screen.getByText('NULL')).toBeInTheDocument();
    });

    // Inspect table opens structure panel
    fireEvent.click(screen.getAllByRole('button', { name: /employees/i })[0]);
    await waitFor(() => {
      expect(screen.getByText('Columns (2)')).toBeInTheDocument();
      expect(screen.getAllByText('full_name').length).toBeGreaterThanOrEqual(3);
    });

    // Destructive SQL confirmation workflow
    fireEvent.change(screen.getByLabelText('SQL Query Editor'), {
      target: { value: 'DROP TABLE employees;' },
    });
    fireEvent.click(screen.getByRole('button', { name: 'Execute' }));

    await waitFor(() => {
      expect(screen.getByText('Confirm DROP SQL Statement')).toBeInTheDocument();
    });
    fireEvent.click(screen.getByRole('button', { name: 'Execute Statement' }));

    await waitFor(() => {
      expect(screen.getByText('DROP OK')).toBeInTheDocument();
    });
  });
});
