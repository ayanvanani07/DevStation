import { Check, ChevronDown, ChevronRight, ShieldAlert, Wrench, X } from 'lucide-react';
import { useState } from 'react';
import { Badge } from '../../../components/ui/Badge';
import { Button } from '../../../components/ui/Button';

export function ToolCallCard({
  call,
  pendingApproval = null,
  onApprove = null,
  onReject = null,
  busy = false,
}) {
  const [expanded, setExpanded] = useState(Boolean(pendingApproval));
  const status = pendingApproval ? 'awaiting_approval' : call.status || 'executed';
  const risk = call.risk_level ?? 0;

  return (
    <div className={`ds-ai-toolcard status-${status}`}>
      <button
        type="button"
        className="ds-ai-toolcard__head"
        onClick={() => setExpanded((v) => !v)}
        aria-expanded={expanded}
      >
        <span className="ds-ai-toolcard__left">
          {expanded ? <ChevronDown size={13} /> : <ChevronRight size={13} />}
          <Wrench size={12} aria-hidden="true" />
          <span className="mono">{call.tool_id}</span>
          <span className={`ds-ai-chip ${risk >= 3 ? 'is-err' : risk === 2 ? 'is-warn' : 'is-ok'}`}>
            L{risk}
          </span>
        </span>
        <span className="ds-ai-toolcard__right">
          {call.duration_ms != null && <span className="mono ds-muted-text">{call.duration_ms}ms</span>}
          <Badge variant={status === 'executed' ? 'success' : status === 'failed' ? 'error' : 'warning'}>
            {status}
          </Badge>
        </span>
      </button>

      {expanded && (
        <div className="ds-ai-toolcard__body">
          {call.arguments && Object.keys(call.arguments).length > 0 && (
            <div className="ds-ai-toolcard__section">
              <div className="ds-ai-toolcard__label">Arguments</div>
              <pre className="ds-ai-toolcard__pre">{JSON.stringify(call.arguments, null, 2)}</pre>
            </div>
          )}
          {call.result && (
            <div className="ds-ai-toolcard__section">
              <div className="ds-ai-toolcard__label">Output</div>
              <pre className="ds-ai-toolcard__pre">
                {typeof call.result === 'string' ? call.result : JSON.stringify(call.result, null, 2)}
              </pre>
            </div>
          )}
          {call.error_message && <div className="ds-ai-banner is-error">{call.error_message}</div>}

          {pendingApproval && onApprove && onReject && (
            <div className="ds-ai-toolcard__actions">
              <span className="ds-ai-chip is-warn">
                <ShieldAlert size={11} />
                Approval required
              </span>
              <div className="ds-ai-btn-row">
                <Button
                  type="button"
                  variant="primary"
                  size="sm"
                  disabled={busy}
                  onClick={() => onApprove(pendingApproval.id)}
                >
                  <Check size={12} />
                  <span>Approve &amp; Execute</span>
                </Button>
                <Button
                  type="button"
                  variant="secondary"
                  size="sm"
                  disabled={busy}
                  onClick={() => onReject(pendingApproval.id)}
                >
                  <X size={12} />
                  <span>Reject</span>
                </Button>
              </div>
            </div>
          )}
        </div>
      )}
    </div>
  );
}
