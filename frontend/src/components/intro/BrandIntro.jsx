import { useCallback, useEffect, useRef, useState } from 'react';
import { APP_VERSION } from '../../constants/version';
import { useMotionPreference } from '../../motion';
import { isDesktopClient } from '../../services/authSessionStore';
import {
  INTRO_REPLAY_EVENT,
  hasSeenWebIntroInSession,
  markWebIntroSeenInSession,
  useIntroPreferences,
} from './introStorage';
import { IntroTransition } from './IntroTransition';
import { SplashScreen } from './SplashScreen';
import './BrandIntro.css';

export function BrandIntro({
  visible,
  statusLabel,
  statusDetail,
  error = null,
  onRetry,
  onContinue,
  onDismiss,
  reduceAnimations = false,
  disableDecorative = false,
  showSkip = true,
}) {
  useEffect(() => {
    if (!visible || !onDismiss) return undefined;
    const onKeyDown = (event) => {
      if (event.key === 'Escape') {
        onDismiss();
      }
    };
    window.addEventListener('keydown', onKeyDown);
    return () => window.removeEventListener('keydown', onKeyDown);
  }, [visible, onDismiss]);

  return (
    <IntroTransition visible={visible} reduceAnimations={reduceAnimations}>
      <SplashScreen
        statusLabel={statusLabel}
        statusDetail={statusDetail}
        error={error}
        onRetry={onRetry}
        onContinue={onContinue || onDismiss}
        onSkip={onDismiss}
        reduceAnimations={reduceAnimations}
        disableDecorative={disableDecorative}
        showSkip={showSkip}
      />
    </IntroTransition>
  );
}

const DEFAULT_MIN_REVEAL_MS = 650;
const REDUCED_MIN_REVEAL_MS = 140;
const MAX_WEB_READINESS_WAIT_MS = 3200;

export function WebsiteIntroCoordinator({
  agentState,
  onReadinessCheck = null,
  minRevealMs = DEFAULT_MIN_REVEAL_MS,
  readinessTimeoutMs = MAX_WEB_READINESS_WAIT_MS,
}) {
  const { preferences } = useIntroPreferences();
  const { effectiveReduced } = useMotionPreference();
  const isDesktop = isDesktopClient();

  const [visible, setVisible] = useState(
    () => !isDesktop && preferences.showWebsiteIntro && !hasSeenWebIntroInSession()
  );
  const [isReplay, setIsReplay] = useState(false);
  const [readinessState, setReadinessState] = useState(() =>
    typeof onReadinessCheck === 'function' ? 'checking' : 'ready'
  );
  const [readinessError, setReadinessError] = useState(null);
  const [retryCounter, setRetryCounter] = useState(0);

  const startedAtRef = useRef(0);
  const exitTimerRef = useRef(null);
  const timeoutTimerRef = useRef(null);

  const clearTimers = useCallback(() => {
    if (exitTimerRef.current) {
      window.clearTimeout(exitTimerRef.current);
      exitTimerRef.current = null;
    }
    if (timeoutTimerRef.current) {
      window.clearTimeout(timeoutTimerRef.current);
      timeoutTimerRef.current = null;
    }
  }, []);

  const dismissIntro = useCallback(() => {
    clearTimers();
    if (!isDesktop) {
      markWebIntroSeenInSession();
    }
    setReadinessError(null);
    setVisible(false);
    setIsReplay(false);
  }, [clearTimers, isDesktop]);

  useEffect(() => {
    const onReplay = () => {
      clearTimers();
      startedAtRef.current = Date.now();
      setReadinessError(null);
      setIsReplay(true);
      setVisible(true);
    };
    window.addEventListener(INTRO_REPLAY_EVENT, onReplay);
    return () => window.removeEventListener(INTRO_REPLAY_EVENT, onReplay);
  }, [clearTimers]);

  useEffect(() => {
    if (!visible) return undefined;
    if (!startedAtRef.current) {
      startedAtRef.current = Date.now();
    }

    const reduced = effectiveReduced || preferences.reduceIntroAnimations;
    const targetRevealMs = reduced ? REDUCED_MIN_REVEAL_MS : minRevealMs;

    if (isReplay) {
      exitTimerRef.current = window.setTimeout(
        () => dismissIntro(),
        reduced ? 420 : 1200
      );
      return clearTimers;
    }

    let cancelled = false;
    const finishToWorkspace = () => {
      if (cancelled) return;
      const elapsed = Date.now() - startedAtRef.current;
      const delay = Math.max(40, targetRevealMs - elapsed);
      exitTimerRef.current = window.setTimeout(() => dismissIntro(), delay);
    };

    if (typeof onReadinessCheck === 'function') {
      timeoutTimerRef.current = window.setTimeout(() => {
        if (!cancelled) {
          setReadinessState('error');
          setReadinessError(
            'Web initialization check is taking longer than expected. You can retry or enter the workspace immediately.'
          );
        }
      }, readinessTimeoutMs);

      Promise.resolve()
        .then(() => onReadinessCheck())
        .then(() => {
          if (cancelled) return;
          clearTimers();
          setReadinessState('ready');
          setReadinessError(null);
          finishToWorkspace();
        })
        .catch((err) => {
          if (cancelled) return;
          clearTimers();
          setReadinessState('error');
          setReadinessError(
            err instanceof Error
              ? err.message
              : 'Web application configuration check failed. Enter workspace to inspect details.'
          );
        });

      return () => {
        cancelled = true;
        clearTimers();
      };
    }

    // Standard website readiness: verify DOM shell mounted, version config present, and bounded font check
    const configValid = typeof APP_VERSION === 'string' && APP_VERSION.length > 0;
    if (!configValid) {
      Promise.resolve().then(() => {
        if (!cancelled) {
          setReadinessState('error');
          setReadinessError('Missing DevStation frontend configuration.');
        }
      });
      return () => {
        cancelled = true;
      };
    }

    const fontCheck =
      typeof document !== 'undefined' && document.fonts?.ready
        ? Promise.race([
            document.fonts.ready.catch(() => undefined),
            new Promise((resolve) => window.setTimeout(resolve, 250)),
          ])
        : Promise.resolve();

    fontCheck.then(() => {
      if (!cancelled) {
        finishToWorkspace();
      }
    });

    return () => {
      cancelled = true;
      clearTimers();
    };
  }, [
    visible,
    isReplay,
    retryCounter,
    onReadinessCheck,
    effectiveReduced,
    preferences.reduceIntroAnimations,
    minRevealMs,
    readinessTimeoutMs,
    dismissIntro,
    clearTimers,
  ]);

  const handleRetry = useCallback(() => {
    setReadinessError(null);
    setReadinessState('checking');
    startedAtRef.current = Date.now();
    setRetryCounter((c) => c + 1);
    if (agentState?.retry) {
      agentState.retry();
    }
  }, [agentState]);

  let statusLabel = 'Opening DevStation workspace...';
  let statusDetail = `v${APP_VERSION} · Web workspace shell initialized`;
  if (isReplay) {
    statusLabel = 'Replaying DevStation introduction';
    statusDetail = 'Workspace remains ready underneath';
  } else if (readinessState === 'checking') {
    statusLabel = 'Verifying web workspace readiness...';
    statusDetail = 'Loading critical styles & configuration';
  } else if (agentState?.status === 'connected') {
    statusLabel = 'Workspace ready';
    statusDetail = 'Connected agent and configuration verified';
  }

  return (
    <BrandIntro
      visible={visible}
      statusLabel={statusLabel}
      statusDetail={statusDetail}
      error={readinessError}
      onRetry={handleRetry}
      onContinue={dismissIntro}
      onDismiss={dismissIntro}
      reduceAnimations={preferences.reduceIntroAnimations}
      disableDecorative={preferences.disableDecorativeAnimations}
    />
  );
}
