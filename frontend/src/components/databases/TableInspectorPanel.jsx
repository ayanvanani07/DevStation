import { GitFork, KeyRound, Play, Table2 } from 'lucide-react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './TableInspectorPanel.css';

export function TableInspectorPanel({ tableDetail, loading, onInsertSelect }) {
  if (loading) {
    return <div className="ds-empty-state">Inspecting table metadata...</div>;
  }

  if (!tableDetail) {
    return (
      <div className="ds-empty-state">
        Select a table or view in the Explorer to inspect columns, keys, indexes, and relationships.
      </div>
    );
  }

  return (
    <div className="ds-db-inspector">
      <div className="ds-db-inspector__head">
        <div className="ds-db-inspector__title">
          <Table2 size={14} />
          <span className="mono">
            {tableDetail.schema}.{tableDetail.name}
          </span>
          <Badge variant="muted">{tableDetail.table_type}</Badge>
          {tableDetail.row_count !== null && tableDetail.row_count !== undefined && (
            <Badge variant="muted">
              <span className="mono">{tableDetail.row_count} rows</span>
            </Badge>
          )}
        </div>
        <Button
          variant="secondary"
          size="sm"
          onClick={() => onInsertSelect(tableDetail)}
        >
          <Play size={12} />
          <span>Preview Rows</span>
        </Button>
      </div>

      <section className="ds-db-inspector__section">
        <h4>Columns ({tableDetail.columns.length})</h4>
        <div className="ds-table-wrap">
          <table className="ds-table">
            <thead>
              <tr>
                <th>Column</th>
                <th>Type</th>
                <th>Nullable</th>
                <th>Keys / Default</th>
              </tr>
            </thead>
            <tbody>
              {tableDetail.columns.map((col) => (
                <tr key={col.name}>
                  <td className="mono">{col.name}</td>
                  <td className="mono">{col.data_type}</td>
                  <td>{col.nullable ? 'YES' : 'NO'}</td>
                  <td>
                    <div className="ds-table__actions">
                      {col.is_primary_key && (
                        <Badge variant="active">
                          <KeyRound size={10} />
                          <span>PK</span>
                        </Badge>
                      )}
                      {col.is_foreign_key && (
                        <Badge variant="warning">
                          <GitFork size={10} />
                          <span>FK → {col.references}</span>
                        </Badge>
                      )}
                      {col.default_value !== null && col.default_value !== undefined && (
                        <span className="mono ds-db-default">={col.default_value}</span>
                      )}
                    </div>
                  </td>
                </tr>
              ))}
            </tbody>
          </table>
        </div>
      </section>

      {tableDetail.foreign_keys.length > 0 && (
        <section className="ds-db-inspector__section">
          <h4>Relationships ({tableDetail.foreign_keys.length})</h4>
          <ul className="ds-db-inspector__list">
            {tableDetail.foreign_keys.map((fk, idx) => (
              <li key={`${fk.column}-${idx}`} className="mono">
                {fk.column} → {fk.referenced_table}.{fk.referenced_column}
                {fk.on_delete ? ` (ON DELETE ${fk.on_delete})` : ''}
              </li>
            ))}
          </ul>
        </section>
      )}

      {tableDetail.indexes.length > 0 && (
        <section className="ds-db-inspector__section">
          <h4>Indexes ({tableDetail.indexes.length})</h4>
          <ul className="ds-db-inspector__list">
            {tableDetail.indexes.map((idx) => (
              <li key={idx.name} className="mono">
                {idx.name} ({idx.columns.join(', ') || idx.origin})
                {idx.unique ? ' [UNIQUE]' : ''}
              </li>
            ))}
          </ul>
        </section>
      )}

      {tableDetail.constraints.length > 0 && (
        <section className="ds-db-inspector__section">
          <h4>Constraints ({tableDetail.constraints.length})</h4>
          <ul className="ds-db-inspector__list">
            {tableDetail.constraints.map((c, idx) => (
              <li key={`${c.name}-${idx}`} className="mono">
                [{c.type}] {c.name}
                {c.detail ? ` — ${c.detail}` : ''}
              </li>
            ))}
          </ul>
        </section>
      )}

      {tableDetail.ddl && (
        <section className="ds-db-inspector__section">
          <h4>DDL Definition</h4>
          <pre className="ds-db-inspector__ddl mono">{tableDetail.ddl}</pre>
        </section>
      )}
    </div>
  );
}
