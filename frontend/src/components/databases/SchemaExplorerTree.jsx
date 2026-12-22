import { ChevronDown, ChevronRight, Eye, Folder, RefreshCw, Search, Table2 } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './SchemaExplorerTree.css';

export function SchemaExplorerTree({
  schemas,
  activeSchema,
  tables,
  selectedTable,
  search,
  loading,
  onSearchChange,
  onSelectSchema,
  onSelectTable,
  onRefresh,
}) {
  const [expandedSchemas, setExpandedSchemas] = useState({});

  const isExpanded = (name) => {
    if (name in expandedSchemas) return expandedSchemas[name];
    return name === activeSchema;
  };

  const toggleSchema = (name) => {
    const next = !isExpanded(name);
    setExpandedSchemas((prev) => ({ ...prev, [name]: next }));
    if (next && name !== activeSchema) {
      onSelectSchema(name);
    }
  };

  return (
    <div className="ds-db-tree">
      <div className="ds-db-tree__head">
        <span className="ds-section-heading">Database Explorer</span>
        <Button
          variant="ghost"
          size="sm"
          onClick={onRefresh}
          title="Refresh schemas & tables"
          aria-label="Refresh explorer"
        >
          <RefreshCw size={13} />
        </Button>
      </div>

      <div className="ds-projects__search-wrap">
        <Search size={13} className="ds-projects__search-icon" />
        <input
          type="search"
          className="ds-input ds-projects__search"
          value={search}
          onChange={(e) => onSearchChange(e.target.value)}
          placeholder="Filter tables & views..."
          aria-label="Search tables"
        />
      </div>

      {loading ? (
        <div className="ds-empty-state">Loading database metadata...</div>
      ) : schemas.length === 0 ? (
        <div className="ds-empty-state">No schemas found.</div>
      ) : (
        <div className="ds-db-tree__list">
          {schemas.map((schema) => {
            const open = isExpanded(schema.name);
            return (
              <div key={schema.name} className="ds-db-schema-group">
                <button
                  type="button"
                  className={`ds-db-schema-btn ${schema.name === activeSchema ? 'is-active' : ''}`}
                  onClick={() => toggleSchema(schema.name)}
                >
                  {open ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
                  <Folder size={13} />
                  <span className="mono">{schema.name}</span>
                  <span className="ds-db-schema-btn__count">
                    {schema.table_count + schema.view_count}
                  </span>
                </button>

                {open && schema.name === activeSchema && (
                  <div className="ds-db-tables-list">
                    {tables.length === 0 ? (
                      <div className="ds-db-tables-empty">No matching objects</div>
                    ) : (
                      tables.map((tbl) => {
                        const selected =
                          selectedTable?.name === tbl.name &&
                          selectedTable?.schema === tbl.schema;
                        return (
                          <button
                            key={`${tbl.schema}.${tbl.name}`}
                            type="button"
                            className={`ds-db-table-btn ${selected ? 'is-selected' : ''}`}
                            onClick={() => onSelectTable(tbl)}
                          >
                            {tbl.table_type === 'view' ? (
                              <Eye size={12} />
                            ) : (
                              <Table2 size={12} />
                            )}
                            <span className="ds-db-table-btn__name mono">{tbl.name}</span>
                            {tbl.row_count !== null && tbl.row_count !== undefined && (
                              <Badge variant="muted">
                                <span className="mono">{tbl.row_count}</span>
                              </Badge>
                            )}
                          </button>
                        );
                      })
                    )}
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}
    </div>
  );
}
