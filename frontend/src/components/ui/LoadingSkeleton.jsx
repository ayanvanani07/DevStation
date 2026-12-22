import { Loader2 } from 'lucide-react';
import './LoadingSkeleton.css';

export function LoadingSkeleton({ variant = 'cards', count = 3, label = 'Loading...' }) {
  return (
    <div className="ds-skel-stack" role="status" aria-busy="true">
      <div className="ds-skel-label">
        <Loader2 size={14} className="ds-spin" />
        <span>{label}</span>
      </div>

      {variant === 'table' ? (
        <div className="ds-skel-table">
          {Array.from({ length: count }).map((_, idx) => (
            <div key={idx} className="ds-skel-row">
              <div className="ds-skel-line ds-skel-line--wide" />
              <div className="ds-skel-line ds-skel-line--mid" />
              <div className="ds-skel-line ds-skel-line--short" />
              <div className="ds-skel-line ds-skel-line--mid" />
            </div>
          ))}
        </div>
      ) : variant === 'timeline' ? (
        <div className="ds-skel-table">
          {Array.from({ length: count }).map((_, idx) => (
            <div key={idx} className="ds-skel-timeline-item">
              <div className="ds-skel-dot" />
              <div style={{ flex: 1, display: 'flex', flexDirection: 'column', gap: 6 }}>
                <div className="ds-skel-line ds-skel-line--mid" />
                <div className="ds-skel-line ds-skel-line--short" />
              </div>
            </div>
          ))}
        </div>
      ) : variant === 'chart' ? (
        <div className="ds-skel-card ds-skel-chart">
          <div className="ds-skel-line ds-skel-line--title" />
          <div className="ds-skel-bars">
            {Array.from({ length: Math.max(count, 6) }).map((_, idx) => (
              <div key={idx} className="ds-skel-bar" style={{ height: `${32 + ((idx * 17) % 60)}%` }} />
            ))}
          </div>
        </div>
      ) : variant === 'workflow' ? (
        <div className="ds-skel-workflow">
          {Array.from({ length: count }).map((_, idx) => (
            <div key={idx} className="ds-skel-card ds-skel-workflow-node">
              <div className="ds-skel-line ds-skel-line--mid" />
              <div className="ds-skel-line ds-skel-line--short" />
            </div>
          ))}
        </div>
      ) : variant === 'diff' ? (
        <div className="ds-skel-table">
          {Array.from({ length: Math.max(count, 4) }).map((_, idx) => (
            <div key={idx} className="ds-skel-line ds-skel-line--wide" />
          ))}
        </div>
      ) : variant === 'settings' ? (
        <div className="ds-skel-table">
          {Array.from({ length: Math.max(count, 3) }).map((_, idx) => (
            <div key={idx} style={{ display: 'flex', flexDirection: 'column', gap: 8, padding: '6px 0' }}>
              <div className="ds-skel-line ds-skel-line--short" />
              <div className="ds-skel-line ds-skel-line--wide" style={{ height: 34 }} />
            </div>
          ))}
        </div>
      ) : (
        <div className="ds-skel-grid">
          {Array.from({ length: count }).map((_, idx) => (
            <div key={idx} className="ds-skel-card">
              <div className="ds-skel-line ds-skel-line--title" />
              <div className="ds-skel-line ds-skel-line--wide" />
              <div className="ds-skel-line ds-skel-line--mid" />
              <div className="ds-skel-line ds-skel-line--short" />
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
