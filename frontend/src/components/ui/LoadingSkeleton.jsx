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
