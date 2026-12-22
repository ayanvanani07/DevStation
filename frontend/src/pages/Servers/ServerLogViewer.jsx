import { Download, Pause, Play, RefreshCw, Search, Trash2 } from 'lucide-react';
import { useEffect, useMemo, useRef, useState } from 'react';
import { Button } from '../../components/ui/Button';
import { fetchServerLogs, getServerLogExportUrl } from '../../services/terminalServerService';

export function ServerLogViewer({ serverId, serverStatus = 'stopped' }) {
  const [lines, setLines] = useState([]);
  const [totalLines, setTotalLines] = useState(0);
  const [search, setSearch] = useState('');
  const [autoScroll, setAutoScroll] = useState(true);
  const [streaming, setStreaming] = useState(false);
  const [loading, setLoading] = useState(true);
  const logBoxRef = useRef(null);

  useEffect(() => {
    let active = true;
    fetchServerLogs(serverId, { limit: 300 })
      .then((res) => {
        if (!active) return;
        setLines(res.lines || []);
        setTotalLines(res.total_lines || 0);
        setLoading(false);
      })
      .catch(() => {
        if (!active) return;
        setLoading(false);
      });

    if (serverStatus !== 'running') {
      return () => {
        active = false;
      };
    }

    const timer = window.setInterval(() => {
      fetchServerLogs(serverId, { limit: 300 })
        .then((res) => {
          if (!active) return;
          setLines(res.lines || []);
          setTotalLines(res.total_lines || 0);
          setStreaming(true);
        })
        .catch(() => {});
    }, 2000);

    return () => {
      active = false;
      window.clearInterval(timer);
      setStreaming(false);
    };
  }, [serverId, serverStatus]);

  useEffect(() => {
    if (autoScroll && logBoxRef.current) {
      logBoxRef.current.scrollTop = logBoxRef.current.scrollHeight;
    }
  }, [lines, autoScroll]);

  const filteredLines = useMemo(() => {
    const q = search.trim().toLowerCase();
    if (!q) return lines;
    return lines.filter((line) => line.toLowerCase().includes(q));
  }, [lines, search]);

  async function handleRefresh() {
    setLoading(true);
    try {
      const res = await fetchServerLogs(serverId, { limit: 300 });
      setLines(res.lines || []);
      setTotalLines(res.total_lines || 0);
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="ds-log-viewer">
      <div className="ds-log-viewer__toolbar">
        <div className="ds-log-viewer__search">
          <Search size={14} />
          <input
            className="ds-input"
            placeholder="Filter logs..."
            value={search}
            onChange={(e) => setSearch(e.target.value)}
          />
        </div>
        <div className="ds-log-viewer__actions">
          <span className="ds-muted">
            {totalLines} stored · {streaming ? 'Live polling' : 'Snapshot'}
          </span>
          <Button variant="secondary" size="sm" onClick={() => setAutoScroll((p) => !p)}>
            {autoScroll ? <Pause size={12} /> : <Play size={12} />}
            {autoScroll ? 'Pause Scroll' : 'Auto-scroll'}
          </Button>
          <Button variant="secondary" size="sm" onClick={() => setLines([])} title="Clear display buffer only">
            <Trash2 size={12} /> Clear View
          </Button>
          <Button variant="secondary" size="sm" onClick={handleRefresh} disabled={loading}>
            <RefreshCw size={12} /> Refresh
          </Button>
          <a
            href={getServerLogExportUrl(serverId)}
            download={`server_${serverId}.log`}
            className="ds-btn ds-btn--secondary ds-btn--sm"
          >
            <Download size={12} /> Export
          </a>
        </div>
      </div>

      <pre ref={logBoxRef} className="ds-log-viewer__box">
        {loading
          ? 'Loading logs...'
          : filteredLines.length === 0
            ? 'No log lines recorded yet.'
            : filteredLines.join('\n')}
      </pre>
    </div>
  );
}
