import { ChevronDown, ChevronRight, Copy, ExternalLink, RefreshCw } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import { Card } from '../ui/Card';
import { StatusIndicator } from '../ui/StatusIndicator';
import { CATEGORY_LABELS } from './categories';
import { ToolDetails } from './ToolDetails';
import './ToolList.css';

function toIndicatorState(health) {
  if (health === 'available') return 'connected';
  if (health === 'error' || health === 'missing') return 'error';
  return 'loading';
}

export function ToolList({
  tools,
  groupedByCategory,
  expandedToolId,
  onToggleExpand,
  onRefreshTool,
  refreshingToolId,
  onCopyPath,
  onOpenDocs,
  pythonDetails,
  nodeDetails,
}) {
  if (tools.length === 0) {
    return (
      <Card title="Development Tools">
        <div className="ds-projects__state">
          No tools match your current search or filter settings.
        </div>
      </Card>
    );
  }

  const sections = groupedByCategory
    ? Object.entries(CATEGORY_LABELS)
        .map(([catId, label]) => ({
          id: catId,
          label,
          items: tools.filter((t) => t.category === catId),
        }))
        .filter((s) => s.items.length > 0)
    : [{ id: 'all', label: 'All Matching Tools', items: tools }];

  return (
    <div className="ds-tool-sections">
      {sections.map((section) => (
        <Card
          key={section.id}
          title={section.label}
          subtitle={`${section.items.length} tool(s)`}
        >
          <div className="ds-table-wrap">
            <table className="ds-table">
              <thead>
                <tr>
                  <th>Tool</th>
                  <th>Status</th>
                  <th>Version</th>
                  <th>Executable Path</th>
                  <th>Health</th>
                  <th>Detected</th>
                  <th>Actions</th>
                </tr>
              </thead>
              <tbody>
                {section.items.map((tool) => {
                  const isExpanded = expandedToolId === tool.tool_id;
                  return (
                    <ToolRowGroup
                      key={tool.tool_id}
                      tool={tool}
                      isExpanded={isExpanded}
                      onToggleExpand={() =>
                        onToggleExpand(isExpanded ? null : tool.tool_id)
                      }
                      onRefresh={() => onRefreshTool(tool.tool_id)}
                      refreshing={refreshingToolId === tool.tool_id}
                      onCopyPath={onCopyPath}
                      onOpenDocs={onOpenDocs}
                      pythonDetails={pythonDetails}
                      nodeDetails={nodeDetails}
                    />
                  );
                })}
              </tbody>
            </table>
          </div>
        </Card>
      ))}
    </div>
  );
}

function ToolRowGroup({
  tool,
  isExpanded,
  onToggleExpand,
  onRefresh,
  refreshing,
  onCopyPath,
  onOpenDocs,
  pythonDetails,
  nodeDetails,
}) {
  return (
    <>
      <tr className="ds-tool-row">
        <td>
          <button
            type="button"
            className="ds-tool-expand-btn"
            onClick={onToggleExpand}
            aria-expanded={isExpanded}
          >
            {isExpanded ? <ChevronDown size={14} /> : <ChevronRight size={14} />}
            <span className="ds-tool-name">{tool.display_name}</span>
          </button>
        </td>
        <td>
          <Badge variant={tool.installed ? 'active' : 'muted'}>
            {tool.installed ? 'Installed' : 'Missing'}
          </Badge>
        </td>
        <td className="mono">{tool.version || '—'}</td>
        <td className="mono ds-tool-path" title={tool.executable_path || ''}>
          {tool.executable_path || '—'}
        </td>
        <td>
          <StatusIndicator state={toIndicatorState(tool.health)} label={tool.health} />
        </td>
        <td className="mono">{new Date(tool.detected_at).toLocaleTimeString()}</td>
        <td>
          <div className="ds-table__actions">
            <Button
              variant="ghost"
              size="sm"
              onClick={onRefresh}
              disabled={refreshing}
              title={`Refresh ${tool.display_name}`}
              aria-label={`Refresh ${tool.display_name}`}
            >
              <RefreshCw size={13} />
            </Button>
            {tool.executable_path && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onCopyPath(tool.executable_path)}
                title="Copy executable path"
                aria-label={`Copy path for ${tool.display_name}`}
              >
                <Copy size={13} />
              </Button>
            )}
            {tool.docs_url && (
              <Button
                variant="ghost"
                size="sm"
                onClick={() => onOpenDocs(tool.docs_url)}
                title="Open documentation"
                aria-label={`Open documentation for ${tool.display_name}`}
              >
                <ExternalLink size={13} />
              </Button>
            )}
          </div>
        </td>
      </tr>
      {isExpanded && (
        <tr className="ds-tool-detail-row">
          <td colSpan={7}>
            <ToolDetails
              tool={tool}
              pythonDetails={tool.tool_id === 'python' ? pythonDetails : null}
              nodeDetails={tool.tool_id === 'node' ? nodeDetails : null}
            />
          </td>
        </tr>
      )}
    </>
  );
}
