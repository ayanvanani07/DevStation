import { X } from 'lucide-react';
import { BrandLogoReveal } from './BrandLogoReveal';
import { BrandNameReveal } from './BrandNameReveal';
import { IntroErrorState } from './IntroErrorState';
import { IntroProgressIndicator } from './IntroProgressIndicator';
import { APP_VERSION } from '../../constants/version';

export function SplashScreen({
  title = 'DEVSTATION',
  tagline = 'LOCAL-FIRST DEVELOPER COMMAND CENTER',
  statusLabel = 'Initializing workspace interface...',
  statusDetail = '',
  error = null,
  onRetry,
  onContinue,
  onSkip,
  reduceAnimations = false,
  disableDecorative = false,
  showSkip = true,
}) {
  return (
    <section
      className="ds-intro-card"
      aria-label="DevStation startup introduction"
      aria-live="polite"
    >
      {showSkip && onSkip && (
        <button
          type="button"
          className="ds-intro-skip"
          onClick={onSkip}
          aria-label="Skip intro"
        >
          <span>Skip</span>
          <X size={13} aria-hidden="true" />
        </button>
      )}

      <div className="ds-intro-center">
        <BrandLogoReveal
          size={56}
          reduceAnimations={reduceAnimations}
          disableDecorative={disableDecorative}
        />
        <BrandNameReveal
          title={title}
          tagline={tagline}
          reduceAnimations={reduceAnimations}
        />
      </div>

      <div className="ds-intro-body">
        {error ? (
          <IntroErrorState
            error={error}
            onRetry={onRetry}
            onContinue={onContinue}
          />
        ) : (
          <IntroProgressIndicator
            label={statusLabel}
            detail={statusDetail}
            reduceAnimations={reduceAnimations}
          />
        )}
      </div>

      <div className="ds-intro-footer">
        <span className="ds-intro-version">v{APP_VERSION}</span>
      </div>
    </section>
  );
}
