import { useMotionPreference } from '../../motion';

export function IntroProgressIndicator({
  label = 'Preparing DevStation workspace...',
  detail = '',
  reduceAnimations = false,
}) {
  const { effectiveReduced } = useMotionPreference();
  const staticMode = effectiveReduced || reduceAnimations;

  return (
    <div className="ds-intro-progress-wrap">
      <div
        className={`ds-intro-track ${staticMode ? 'is-static' : ''}`.trim()}
        role="progressbar"
        aria-label={label}
        aria-busy="true"
      >
        <div className="ds-intro-scanline" />
      </div>
      {label ? <p className="ds-intro-status-label">{label}</p> : null}
      {detail ? <p className="ds-intro-status-detail">{detail}</p> : null}
    </div>
  );
}
