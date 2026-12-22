import { DURATIONS } from './durations';
import { EASINGS } from './easings';
import { SPRINGS } from './springs';

export const TRANSITIONS = {
  instant: { duration: DURATIONS.instant, ease: EASINGS.standard },
  fast: { duration: DURATIONS.fast, ease: EASINGS.standard },
  normal: { duration: DURATIONS.normal, ease: EASINGS.easeOut },
  moderate: { duration: DURATIONS.moderate, ease: EASINGS.easeOut },
  slow: { duration: DURATIONS.slow, ease: EASINGS.easeOut },
  spring: SPRINGS.standard,
  springSnappy: SPRINGS.snappy,
  springGentle: SPRINGS.gentle,
};
