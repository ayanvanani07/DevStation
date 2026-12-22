import { Check, Plus, Radar } from 'lucide-react';
import { useState } from 'react';
import { Modal } from '../../components/common/Modal';
import { Badge } from '../../components/ui/Badge';
import { Button } from '../../components/ui/Button';

export function ServerDiscoveryModal({
  open,
  candidates = [],
  discovering = false,
  onRefresh,
  onRegisterCandidate,
  onClose,
}) {
  const [busyIndex, setBusyIndex] = useState(null);

  return (
    <Modal open={open} title="Discover Local Development Servers" onClose={onClose} maxWidth={720}>
      <div className="ds-discovery">
        <div className="ds-discovery__head">
          <p className="ds-muted">
            Read-only scan of registered DevStation projects for Vite, Next.js, Angular, Express, FastAPI, Django, Flask, and Laravel dev scripts. Registered servers require your explicit start action.
          </p>
          <Button variant="secondary" size="sm" onClick={onRefresh} disabled={discovering}>
            <Radar size={14} /> {discovering ? 'Scanning...' : 'Rescan Projects'}
          </Button>
        </div>

        {candidates.length === 0 ? (
          <div className="ds-empty-box">
            No unregistered server configurations found across your registered projects.
          </div>
        ) : (
          <div className="ds-discovery__list">
            {candidates.map((cand, idx) => (
              <div key={`${cand.working_directory}:${cand.startup_command}`} className="ds-discovery__item">
                <div>
                  <div className="ds-discovery__title">
                    <strong>{cand.suggested_name}</strong>
                    <Badge variant="neutral">{cand.framework}</Badge>
                    {cand.expected_port && <Badge variant="neutral">Port {cand.expected_port}</Badge>}
                  </div>
                  <code>{cand.startup_command}</code>
                  <div className="ds-muted">{cand.working_directory} · Source: {cand.detection_source}</div>
                </div>
                {cand.already_registered ? (
                  <Badge variant="success">
                    <Check size={12} /> Registered
                  </Badge>
                ) : (
                  <Button
                    variant="primary"
                    size="sm"
                    disabled={busyIndex === idx}
                    onClick={async () => {
                      setBusyIndex(idx);
                      try {
                        await onRegisterCandidate(cand);
                      } finally {
                        setBusyIndex(null);
                      }
                    }}
                  >
                    <Plus size={12} /> {busyIndex === idx ? 'Saving...' : 'Register'}
                  </Button>
                )}
              </div>
            ))}
          </div>
        )}
      </div>
    </Modal>
  );
}
