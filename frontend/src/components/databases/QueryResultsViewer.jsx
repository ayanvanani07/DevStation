import { ArrowDown, ArrowUp, ChevronLeft, ChevronRight, Copy, Download, Search } from 'lucide-react';
import { useMemo, useRef, useState } from 'react';
import { Badge } from '../ui/Badge';
import { Button } from '../ui/Button';
import './QueryResultsViewer.css';

function escapeCsvCell(val) {
  if (val === null || val === undefined) return '';
  const str = String(val);
  if (str.includes('"') || str.includes(',') || str.includes('\n') || str.includes('\r')) {
    return `"${str.replace(/"/g, '""')}"`;
  }
  return str;
}

export function QueryResultsViewer({
  result,
  loading,
  error,
  pageSize,
  onPageChange,
  onPageSizeChange,
}) {
  const [searchTerm, setSearchTerm] = useState('');
  const [sortColIdx, setSortColIdx] = useState(null);
  const [sortDir, setSortDir] = useState('asc');
  const [selectedCell, setSelectedCell] = useState(null); // { rowIdx, colIdx, value, row }
  const [colWidths, setColWidths] = useState({});
  const [copiedLabel, setCopiedLabel] = useState(null);
  const resizeRef = useRef(null);

  const columns = useMemo(() => result?.columns || [], [result]);
  const rawRows = useMemo(() => result?.rows || [], [result]);

  const processedRows = useMemo(() => {
    const q = searchTerm.trim().toLowerCase();
    let list = q
      ? rawRows.filter((row) =>
          row.some((cell) => (cell === null ? 'null' : String(cell)).toLowerCase().includes(q))
        )
      : [...rawRows];

    if (sortColIdx !== null && sortColIdx >= 0 && sortColIdx < columns.length) {
      list.sort((a, b) => {
        const va = a[sortColIdx];
        const vb = b[sortColIdx];
        if (va === null && vb === null) return 0;
        if (va === null) return sortDir === 'asc' ? -1 : 1;
        if (vb === null) return sortDir === 'asc' ? 1 : -1;
        if (typeof va === 'number' && typeof vb === 'number') {
          return sortDir === 'asc' ? va - vb : vb - va;
        }
        const cmp = String(va).localeCompare(String(vb));
        return sortDir === 'asc' ? cmp : -cmp;
      });
    }
    return list;
  }, [rawRows, searchTerm, sortColIdx, sortDir, columns.length]);

  const toggleSort = (idx) => {
    if (sortColIdx === idx) {
      if (sortDir === 'asc') {
        setSortDir('desc');
      } else {
        setSortColIdx(null);
      }
    } else {
      setSortColIdx(idx);
      setSortDir('asc');
    }
  };

  const startResize = (e, idx) => {
    e.preventDefault();
    e.stopPropagation();
    const startX = e.clientX;
    const initialWidth = colWidths[idx] || 160;
    resizeRef.current = { idx, startX, initialWidth };

    const onMove = (moveEvt) => {
      if (!resizeRef.current) return;
      const delta = moveEvt.clientX - resizeRef.current.startX;
      const next = Math.max(80, Math.min(600, resizeRef.current.initialWidth + delta));
      setColWidths((prev) => ({ ...prev, [resizeRef.current.idx]: next }));
    };

    const onUp = () => {
      resizeRef.current = null;
      window.removeEventListener('mousemove', onMove);
      window.removeEventListener('mouseup', onUp);
    };

    window.addEventListener('mousemove', onMove);
    window.addEventListener('mouseup', onUp);
  };

  const copyText = async (text, label) => {
    try {
      if (navigator?.clipboard?.writeText) {
        await navigator.clipboard.writeText(text);
        setCopiedLabel(label);
        setTimeout(() => setCopiedLabel(null), 1500);
      }
    } catch {
      // Clipboard unavailable.
    }
  };

  const handleCopyCell = () => {
    if (!selectedCell) return;
    const text = selectedCell.value === null ? 'NULL' : String(selectedCell.value);
    copyText(text, 'cell');
  };

  const handleCopyRow = () => {
    if (!selectedCell) return;
    const obj = {};
    columns.forEach((c, idx) => {
      obj[c.name] = selectedCell.row[idx];
    });
    copyText(JSON.stringify(obj, null, 2), 'row');
  };

  const triggerDownload = (content, filename, mimeType) => {
    const blob = new Blob([content], { type: mimeType });
    const url = URL.createObjectURL(blob);
    const anchor = document.createElement('a');
    anchor.href = url;
    anchor.download = filename;
    anchor.click();
    URL.revokeObjectURL(url);
  };

  const handleExportCsv = () => {
    const headerLine = columns.map((c) => escapeCsvCell(c.name)).join(',');
    const bodyLines = processedRows.map((r) => r.map((v) => escapeCsvCell(v)).join(','));
    triggerDownload([headerLine, ...bodyLines].join('\n'), 'query_results.csv', 'text/csv');
  };

  const handleExportJson = () => {
    const objs = processedRows.map((r) => {
      const item = {};
      columns.forEach((c, idx) => {
        item[c.name] = r[idx];
      });
      return item;
    });
    triggerDownload(JSON.stringify(objs, null, 2), 'query_results.json', 'application/json');
  };

  if (loading) {
    return <div className="ds-empty-state">Executing SQL statement...</div>;
  }

  if (error) {
    return (
      <div className="ds-form__error" role="alert">
        {error}
      </div>
    );
  }

  if (!result) {
    return (
      <div className="ds-empty-state">
        Write a single SQL statement above and click Execute (Ctrl+Enter) to view results.
      </div>
    );
  }

  if (!result.has_result_set) {
    return (
      <div className="ds-db-dml-banner" role="status">
        <Badge variant="success">{result.primary_verb} OK</Badge>
        <span className="mono">
          Affected rows: {result.affected_rows ?? 0} • Duration: {result.duration_ms} ms
        </span>
      </div>
    );
  }

  return (
    <div className="ds-db-results">
      <div className="ds-db-results__toolbar">
        <div className="ds-db-results__stats">
          <Badge variant="active">{result.primary_verb}</Badge>
          <span className="mono">
            {processedRows.length} shown ({result.total_rows} fetched)
          </span>
          <span className="mono">{result.duration_ms} ms</span>
          {result.truncated && (
            <Badge variant="warning">Row limit reached (max rows cap)</Badge>
          )}
        </div>

        <div className="ds-db-results__actions">
          <div className="ds-projects__search-wrap">
            <Search size={13} className="ds-projects__search-icon" />
            <input
              type="search"
              className="ds-input ds-projects__search"
              value={searchTerm}
              onChange={(e) => setSearchTerm(e.target.value)}
              placeholder="Search results..."
              aria-label="Search query results"
            />
          </div>

          {selectedCell && (
            <>
              <Button variant="secondary" size="sm" onClick={handleCopyCell}>
                <Copy size={12} />
                <span>{copiedLabel === 'cell' ? 'Copied Cell' : 'Copy Cell'}</span>
              </Button>
              <Button variant="secondary" size="sm" onClick={handleCopyRow}>
                <Copy size={12} />
                <span>{copiedLabel === 'row' ? 'Copied Row' : 'Copy Row'}</span>
              </Button>
            </>
          )}

          <Button variant="secondary" size="sm" onClick={handleExportCsv}>
            <Download size={12} />
            <span>CSV</span>
          </Button>
          <Button variant="secondary" size="sm" onClick={handleExportJson}>
            <Download size={12} />
            <span>JSON</span>
          </Button>
        </div>
      </div>

      <div className="ds-db-results__grid-wrap">
        <table className="ds-db-results__table">
          <thead>
            <tr>
              <th className="ds-db-results__row-num">#</th>
              {columns.map((col, idx) => (
                <th
                  key={`${col.name}-${idx}`}
                  style={{
                    width: `${colWidths[idx] || 160}px`,
                    minWidth: `${colWidths[idx] || 120}px`,
                  }}
                >
                  <button
                    type="button"
                    className="ds-db-results__sort-btn"
                    onClick={() => toggleSort(idx)}
                  >
                    <span className="mono">{col.name}</span>
                    {col.data_type && (
                      <span className="ds-db-results__col-type mono">{col.data_type}</span>
                    )}
                    {sortColIdx === idx &&
                      (sortDir === 'asc' ? <ArrowUp size={11} /> : <ArrowDown size={11} />)}
                  </button>
                  <span
                    className="ds-db-results__resizer"
                    role="separator"
                    onMouseDown={(e) => startResize(e, idx)}
                  />
                </th>
              ))}
            </tr>
          </thead>
          <tbody>
            {processedRows.length === 0 ? (
              <tr>
                <td colSpan={columns.length + 1} className="ds-empty-state">
                  No rows match filter.
                </td>
              </tr>
            ) : (
              processedRows.map((row, rIdx) => (
                <tr
                  key={rIdx}
                  className={selectedCell?.rowIdx === rIdx ? 'is-row-selected' : ''}
                >
                  <td className="ds-db-results__row-num mono">
                    {(result.page - 1) * result.page_size + rIdx + 1}
                  </td>
                  {row.map((cell, cIdx) => {
                    const isCellSel =
                      selectedCell?.rowIdx === rIdx && selectedCell?.colIdx === cIdx;
                    return (
                      <td
                        key={cIdx}
                        className={`mono ${isCellSel ? 'is-cell-selected' : ''}`}
                        onClick={() =>
                          setSelectedCell({ rowIdx: rIdx, colIdx: cIdx, value: cell, row })
                        }
                        title={cell === null ? 'NULL' : String(cell)}
                      >
                        {cell === null ? (
                          <span className="ds-db-null">NULL</span>
                        ) : typeof cell === 'boolean' ? (
                          String(cell)
                        ) : (
                          String(cell)
                        )}
                      </td>
                    );
                  })}
                </tr>
              ))
            )}
          </tbody>
        </table>
      </div>

      <div className="ds-db-results__pagination">
        <div className="ds-db-results__page-size">
          <span>Rows per page</span>
          <select
            className="ds-input mono"
            value={pageSize}
            onChange={(e) => onPageSizeChange(Number(e.target.value))}
            aria-label="Rows per page"
          >
            {[50, 100, 250, 500].map((n) => (
              <option key={n} value={n}>
                {n}
              </option>
            ))}
          </select>
        </div>

        <div className="ds-db-results__page-nav">
          <Button
            variant="secondary"
            size="sm"
            disabled={result.page <= 1}
            onClick={() => onPageChange(result.page - 1)}
            aria-label="Previous results page"
          >
            <ChevronLeft size={13} />
            <span>Prev</span>
          </Button>
          <span className="mono">
            Page {result.page} of {result.total_pages}
          </span>
          <Button
            variant="secondary"
            size="sm"
            disabled={result.page >= result.total_pages}
            onClick={() => onPageChange(result.page + 1)}
            aria-label="Next results page"
          >
            <span>Next</span>
            <ChevronRight size={13} />
          </Button>
        </div>
      </div>
    </div>
  );
}
