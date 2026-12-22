export function ResponseHeaders({ headers }) {
  if (!headers || headers.length === 0) {
    return <div className="ds-kv-editor__empty">No response headers received.</div>;
  }

  return (
    <div className="ds-table-wrap">
      <table className="ds-table">
        <thead>
          <tr>
            <th>Header</th>
            <th>Value</th>
          </tr>
        </thead>
        <tbody>
          {headers.map((h, idx) => (
            <tr key={`${h.key}-${idx}`}>
              <td className="mono">{h.key}</td>
              <td className="mono">{h.value}</td>
            </tr>
          ))}
        </tbody>
      </table>
    </div>
  );
}
