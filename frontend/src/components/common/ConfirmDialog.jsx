import { Button } from '../ui/Button';
import { Modal } from './Modal';
import './ConfirmDialog.css';

export function ConfirmDialog({
  open,
  title,
  message,
  detail,
  confirmLabel = 'Confirm',
  cancelLabel = 'Cancel',
  busy = false,
  onConfirm,
  onCancel,
}) {
  return (
    <Modal open={open} title={title} onClose={onCancel} maxWidth={460}>
      <div className="ds-confirm">
        <p className="ds-confirm__message">{message}</p>
        {detail && <p className="ds-confirm__detail">{detail}</p>}
        <div className="ds-confirm__actions">
          <Button variant="secondary" size="sm" onClick={onCancel} disabled={busy}>
            {cancelLabel}
          </Button>
          <Button
            variant="primary"
            size="sm"
            onClick={onConfirm}
            disabled={busy}
            className="ds-confirm__danger-btn"
          >
            {busy ? 'Working...' : confirmLabel}
          </Button>
        </div>
      </div>
    </Modal>
  );
}
