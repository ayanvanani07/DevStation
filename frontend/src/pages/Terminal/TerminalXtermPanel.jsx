import { FitAddon } from '@xterm/addon-fit';
import { Terminal } from '@xterm/xterm';
import '@xterm/xterm/css/xterm.css';
import { Play, Square, Terminal as TerminalIcon, Trash2 } from 'lucide-react';
import { useEffect, useRef, useState } from 'react';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';
import {
  executeTerminalCommand,
  interruptTerminalSession,
  openTerminalWebSocket,
  resizeTerminalSession,
} from '../../services/terminalServerService';

export function TerminalXtermPanel({
  session,
  fontSize = 13,
  fontFamily = "'JetBrains Mono', monospace",
  active = true,
  onFocusPane,
  onSessionUpdate,
  onCommandRecorded,
}) {
  const containerRef = useRef(null);
  const termRef = useRef(null);
  const fitRef = useRef(null);
  const wsRef = useRef(null);
  const pendingFallbackRef = useRef('');
  const flushTimerRef = useRef(null);

  const [wsStatus, setWsStatus] = useState('connecting');
  const [xtermReady, setXtermReady] = useState(false);
  const [commandInput, setCommandInput] = useState('');
  const [fallbackLog, setFallbackLog] = useState(session.recent_output || '');

  useEffect(() => {
    const container = containerRef.current;
    if (!container) return undefined;

    let term = null;
    let fitAddon = null;
    let resizeObserver = null;
    let resizeRaf = null;
    let lastWidth = 0;
    let lastHeight = 0;
    let lastCols = 0;
    let lastRows = 0;

    try {
      term = new Terminal({
        cursorBlink: true,
        fontSize,
        fontFamily,
        scrollback: 3000,
        convertEol: true,
        theme: {
          background: '#09090B',
          foreground: '#F4F4F5',
          cursor: '#F4F4F5',
          selectionBackground: '#3F3F46',
          black: '#18181B',
          brightBlack: '#52525B',
          white: '#F4F4F5',
          brightWhite: '#FFFFFF',
          green: '#10B981',
          red: '#EF4444',
          yellow: '#F59E0B',
          blue: '#60A5FA',
        },
      });
      fitAddon = new FitAddon();
      term.loadAddon(fitAddon);
      term.open(container);
      try {
        fitAddon.fit();
      } catch {
        // Ignore fit error when container width/height is zero in test DOM
      }

      if (session.recent_output) {
        term.write(session.recent_output);
      }

      term.onData((data) => {
        const ws = wsRef.current;
        if (ws && ws.readyState === WebSocket.OPEN) {
          ws.send(JSON.stringify({ type: 'input', data }));
        }
      });

      termRef.current = term;
      fitRef.current = fitAddon;
      queueMicrotask(() => setXtermReady(true));

      if (typeof ResizeObserver !== 'undefined') {
        resizeObserver = new ResizeObserver((entries) => {
          const entry = entries[0];
          const rect = entry?.contentRect || container.getBoundingClientRect();
          const width = Math.round(rect.width);
          const height = Math.round(rect.height);
          if (width <= 0 || height <= 0) return;
          if (width === lastWidth && height === lastHeight) return;
          lastWidth = width;
          lastHeight = height;

          if (resizeRaf) window.cancelAnimationFrame(resizeRaf);
          resizeRaf = window.requestAnimationFrame(() => {
            resizeRaf = null;
            try {
              fitAddon.fit();
              const cols = term.cols || 100;
              const rows = term.rows || 28;
              if (cols === lastCols && rows === lastRows) return;
              lastCols = cols;
              lastRows = rows;
              const ws = wsRef.current;
              if (ws && ws.readyState === WebSocket.OPEN) {
                ws.send(JSON.stringify({ type: 'resize', cols, rows }));
              } else if (session.live) {
                resizeTerminalSession(session.session_uid, cols, rows).catch(() => {});
              }
            } catch {
              // Ignore zero-size DOM resize in background tabs
            }
          });
        });
        resizeObserver.observe(container);
      }
    } catch {
      // Fallback safely in headless DOM environments without full Canvas
    }

    const ws = openTerminalWebSocket(session.session_uid, {
      onReady: () => {
        setWsStatus('connected');
      },
      onOutput: (text) => {
        if (termRef.current) {
          termRef.current.write(text);
        }
        pendingFallbackRef.current += text;
        if (!flushTimerRef.current) {
          flushTimerRef.current = window.setTimeout(() => {
            const chunk = pendingFallbackRef.current;
            pendingFallbackRef.current = '';
            flushTimerRef.current = null;
            if (chunk) {
              setFallbackLog((prev) => (prev + chunk).slice(-16000));
            }
          }, 32);
        }
      },
      onExit: (msg) => {
        setWsStatus('exited');
        if (termRef.current) {
          termRef.current.writeln(`\r\n[Session exited with code ${msg.exit_code ?? 0}]`);
        }
        onSessionUpdate?.({
          ...session,
          status: msg.status || 'exited',
          exit_code: msg.exit_code,
          live: false,
        });
      },
      onError: () => {
        setWsStatus('error');
      },
      onClose: () => {
        setWsStatus((prev) => (prev === 'exited' ? 'exited' : 'closed'));
      },
    });
    wsRef.current = ws;

    return () => {
      if (resizeRaf) {
        window.cancelAnimationFrame(resizeRaf);
        resizeRaf = null;
      }
      if (flushTimerRef.current) {
        window.clearTimeout(flushTimerRef.current);
        flushTimerRef.current = null;
      }
      if (resizeObserver) resizeObserver.disconnect();
      if (ws) {
        try {
          ws.close();
        } catch {
          // Ignore close failure
        }
      }
      wsRef.current = null;
      if (term) {
        try {
          term.dispose();
        } catch {
          // Ignore dispose failure
        }
      }
      termRef.current = null;
      fitRef.current = null;
    };
    // Intentionally keyed to session_uid/font styling only
    // eslint-disable-next-line react-hooks/exhaustive-deps
  }, [session.session_uid, fontSize, fontFamily]);

  async function handleRunBar(e) {
    e.preventDefault();
    const cmd = commandInput.trim();
    if (!cmd) return;
    try {
      const entry = await executeTerminalCommand(session.session_uid, cmd, true);
      setCommandInput('');
      onCommandRecorded?.(entry);
    } catch {
      // Errors surface cleanly in pane/status
    }
  }

  async function handleInterrupt() {
    const ws = wsRef.current;
    if (ws && ws.readyState === WebSocket.OPEN) {
      ws.send(JSON.stringify({ type: 'signal', signal: 'SIGINT' }));
    } else {
      await interruptTerminalSession(session.session_uid).catch(() => {});
    }
  }

  function handleClearDisplay() {
    if (termRef.current) {
      termRef.current.clear();
    }
    setFallbackLog('');
  }

  return (
    <div
      className={`ds-term-pane ${active ? 'ds-term-pane--active' : ''}`}
      onClick={() => onFocusPane?.(session.session_uid)}
    >
      <div className="ds-term-pane__header">
        <div className="ds-term-pane__meta">
          <TerminalIcon size={14} aria-hidden="true" />
          <span className="ds-term-pane__title">{session.name}</span>
          <Badge variant={session.live ? 'success' : 'neutral'}>{session.status}</Badge>
          <Badge variant="neutral">{session.pty_backend === 'conpty' ? 'ConPTY' : 'Piped'}</Badge>
          {session.pid && <span className="ds-term-pane__pid">PID {session.pid}</span>}
          <span className="ds-term-pane__cwd" title={session.working_directory}>
            {session.working_directory}
          </span>
        </div>
        <div className="ds-term-pane__actions">
          <span className={`ds-term-ws-pill is-${wsStatus}`}>
            <span className={`ds-dot ${wsStatus === 'connected' ? 'ds-dot--online' : ''}`} />
            {wsStatus}
          </span>
          <Button
            variant="secondary"
            size="sm"
            onClick={handleInterrupt}
            disabled={!session.live}
            title="Send Ctrl+C Interrupt"
          >
            <Square size={11} /> Ctrl+C
          </Button>
          <Button variant="ghost" size="sm" onClick={handleClearDisplay} title="Clear terminal screen">
            <Trash2 size={12} />
          </Button>
        </div>
      </div>

      <div className="ds-term-pane__xterm-wrap">
        <div ref={containerRef} className="ds-term-pane__xterm" aria-label={`Terminal ${session.name}`}>
          {!xtermReady && fallbackLog && (
            <pre className="ds-term-pane__fallback">{fallbackLog}</pre>
          )}
        </div>
      </div>

      <form className="ds-term-pane__cmdbar" onSubmit={handleRunBar}>
        <div className="ds-term-pane__prompt-wrap">
          <span className="ds-term-pane__prompt-glyph" aria-hidden="true">
            &gt;
          </span>
          <input
            type="text"
            className="ds-input ds-term-pane__cmdinput"
            placeholder={
              session.live
                ? 'Send command (recorded in redacted history)...'
                : 'Session exited — open a new session to run commands'
            }
            value={commandInput}
            onChange={(e) => setCommandInput(e.target.value)}
            disabled={!session.live}
          />
        </div>
        <Button type="submit" variant="primary" size="sm" disabled={!session.live || !commandInput.trim()}>
          <Play size={12} /> Run
        </Button>
      </form>
    </div>
  );
}
