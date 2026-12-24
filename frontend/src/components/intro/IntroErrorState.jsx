import { AlertTriangle, ArrowRight, RefreshCw } from 'lucide-react';
import { Button } from '../ui/Button';

export function IntroErrorState({
  title = 'Connection Verification Required',
  error = 'Unable to verify local agent connectivity within the startup window.',
  onRetry,
  onContinue,
  retryLabel = 'Retry Connection',
  continueLabel = 'Enter Workspace',
}) {
  return (
    <div className="ds-intro-error" role="alert">
      <div className="ds-intro-error__head">
        <AlertTriangle size={15} aria-hidden="true" />
        <span>{title}</span>
      </div>
      <p className="ds-intro-error__msg">{error}</p>
      <div className="ds-intro-error__actions">
        {onRetry && (
          <Button variant="primary" size="sm" onClick={onRetry}>
            <RefreshCw size={13} />
            <span>{retryLabel}</span>
          </Button>
        )}
        {onContinue && (
          <Button variant="secondary" size="sm" onClick={onContinue}>
            <span>{continueLabel}</span>
            <ArrowRight size={13} />
          </Button>
        )}
      </div>
    </div>
  );
}
