import { AlertTriangle } from 'lucide-react';
import { useMemo, useState } from 'react';
import { EnvironmentFilters } from '../../components/environment/EnvironmentFilters';
import { EnvironmentSummary } from '../../components/environment/EnvironmentSummary';
import { ToolList } from '../../components/environment/ToolList';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import { Card } from '../../components/ui/Card';
import { useEnvironment } from '../../hooks/useEnvironment';
import './Environment.css';

export function EnvironmentPage() {
  const {
    overview,
    pythonDetails,
    nodeDetails,
    loading,
    scanning,
    refreshingToolId,
    error,
    scan,
    refreshTool,
  } = useEnvironment();

  const [search, setSearch] = useState('');
  const [category, setCategory] = useState('all');
  const [health, setHealth] = useState('all');
  const [installedFilter, setInstalledFilter] = useState('all');
  const [sortBy, setSortBy] = useState('category');
  const [expandedToolId, setExpandedToolId] = useState(null);
  const [showDiagnostics, setShowDiagnostics] = useState(false);
  const [notice, setNotice] = useState(null);

  const filteredTools = useMemo(() => {
    const list = overview?.tools || [];
    const q = search.trim().toLowerCase();

    const matched = list.filter((tool) => {
      if (category !== 'all' && tool.category !== category) return false;
      if (health !== 'all' && tool.health !== health) return false;
      if (installedFilter === 'installed' && !tool.installed) return false;
      if (installedFilter === 'missing' && tool.installed) return false;
      if (q) {
        const hay = `${tool.display_name} ${tool.tool_id} ${tool.version || ''} ${
          tool.executable_path || ''
        }`.toLowerCase();
        if (!hay.includes(q)) return false;
      }
      return true;
    });

    if (sortBy === 'name') {
      return [...matched].sort((a, b) => a.display_name.localeCompare(b.display_name));
    }
    return matched;
  }, [overview, search, category, health, installedFilter, sortBy]);

  const handleCopyPath = async (exePath) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(exePath);
        setNotice(`Copied path: ${exePath}`);
      }
    } catch {
      setNotice(`Executable path: ${exePath}`);
    }
  };

  const handleOpenDocs = async (url) => {
    if (window.devstationDesktop?.openExternalUrl) {
      await window.devstationDesktop.openExternalUrl(url);
    } else {
      window.open(url, '_blank', 'noopener,noreferrer');
    }
  };

  const handleRefreshSingle = async (toolId) => {
    try {
      const updated = await refreshTool(toolId);
      setNotice(`Refreshed ${updated.display_name}: ${updated.health}`);
    } catch (err) {
      setNotice(err instanceof Error ? err.message : 'Unable to refresh tool.');
    }
  };

  return (
    <div className="ds-environment">
      <EnvironmentFilters
        search={search}
        onSearchChange={setSearch}
        category={category}
        onCategoryChange={setCategory}
        health={health}
        onHealthChange={setHealth}
        installedFilter={installedFilter}
        onInstalledFilterChange={setInstalledFilter}
        sortBy={sortBy}
        onSortByChange={setSortBy}
        scanning={scanning}
        onScan={scan}
      />

      {notice && (
        <div className="ds-notice" role="status">
          <span className="mono">{notice}</span>
          <button type="button" className="ds-notice__close" onClick={() => setNotice(null)}>
            Dismiss
          </button>
        </div>
      )}

      {error && (
        <div className="ds-alert ds-alert--error" role="alert">
          <div className="ds-alert__content">
            <AlertTriangle size={18} className="ds-alert__icon" />
            <div>
              <h2 className="ds-alert__title">Environment Scan Failed</h2>
              <p className="ds-alert__message">{error}</p>
            </div>
          </div>
          <Button variant="primary" size="sm" onClick={scan}>
            Retry Scan
          </Button>
        </div>
      )}

      {loading && !overview ? (
        <Card title="Development Environment">
          <div className="ds-projects__state">
            Scanning installed runtimes, package managers, Git, Docker, and tools...
          </div>
        </Card>
      ) : overview ? (
        <>
          <EnvironmentSummary summary={overview.summary} system={overview.system} />

          {overview.diagnostics?.length > 0 && (
            <Card
              title="Environment Diagnostics"
              subtitle={`${overview.diagnostics.length} warning or missing tool diagnostic(s)`}
              action={
                <Button
                  variant="secondary"
                  size="sm"
                  onClick={() => setShowDiagnostics((prev) => !prev)}
                >
                  {showDiagnostics ? 'Hide Diagnostics' : 'View Diagnostics'}
                </Button>
              }
            >
              {showDiagnostics ? (
                <div className="ds-table-wrap">
                  <table className="ds-table">
                    <thead>
                      <tr>
                        <th>Tool</th>
                        <th>Health</th>
                        <th>Message</th>
                        <th>Guidance</th>
                      </tr>
                    </thead>
                    <tbody>
                      {overview.diagnostics.map((item) => (
                        <tr key={item.tool_id}>
                          <td>{item.display_name}</td>
                          <td>
                            <Badge variant={item.health === 'error' ? 'error' : 'muted'}>
                              {item.health}
                            </Badge>
                          </td>
                          <td>{item.message}</td>
                          <td className="ds-table__desc">{item.guidance || '—'}</td>
                        </tr>
                      ))}
                    </tbody>
                  </table>
                </div>
              ) : (
                <p className="ds-detail-text">
                  Click &ldquo;View Diagnostics&rdquo; to inspect missing dependencies, daemon
                  warnings, and installation guidance.
                </p>
              )}
            </Card>
          )}

          <ToolList
            tools={filteredTools}
            groupedByCategory={sortBy === 'category'}
            expandedToolId={expandedToolId}
            onToggleExpand={setExpandedToolId}
            onRefreshTool={handleRefreshSingle}
            refreshingToolId={refreshingToolId}
            onCopyPath={handleCopyPath}
            onOpenDocs={handleOpenDocs}
            pythonDetails={pythonDetails}
            nodeDetails={nodeDetails}
          />
        </>
      ) : null}
    </div>
  );
}
