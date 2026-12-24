import { useCallback, useEffect, useState } from 'react';
import { isDesktopClient } from '../../services/authSessionStore';

export const INTRO_PREFS_STORAGE_KEY = 'devstation.intro.preferences';
export const WEB_INTRO_SESSION_KEY = 'devstation.intro.web_session_seen';
export const INTRO_REPLAY_EVENT = 'devstation:intro-replay';
export const INTRO_PREFS_EVENT = 'devstation:intro-prefs-changed';

export const DEFAULT_INTRO_PREFERENCES = {
  showDesktopSplash: true,
  showWebsiteIntro: true,
  reduceIntroAnimations: false,
  disableDecorativeAnimations: false,
};

export function sanitizeIntroPreferences(raw) {
  const src = raw && typeof raw === 'object' ? raw : {};
  return {
    showDesktopSplash:
      typeof src.showDesktopSplash === 'boolean'
        ? src.showDesktopSplash
        : DEFAULT_INTRO_PREFERENCES.showDesktopSplash,
    showWebsiteIntro:
      typeof src.showWebsiteIntro === 'boolean'
        ? src.showWebsiteIntro
        : DEFAULT_INTRO_PREFERENCES.showWebsiteIntro,
    reduceIntroAnimations:
      typeof src.reduceIntroAnimations === 'boolean'
        ? src.reduceIntroAnimations
        : DEFAULT_INTRO_PREFERENCES.reduceIntroAnimations,
    disableDecorativeAnimations:
      typeof src.disableDecorativeAnimations === 'boolean'
        ? src.disableDecorativeAnimations
        : DEFAULT_INTRO_PREFERENCES.disableDecorativeAnimations,
  };
}

export function readIntroPreferences() {
  if (typeof window === 'undefined') {
    return { ...DEFAULT_INTRO_PREFERENCES };
  }
  try {
    const raw = window.localStorage.getItem(INTRO_PREFS_STORAGE_KEY);
    if (!raw) return { ...DEFAULT_INTRO_PREFERENCES };
    return sanitizeIntroPreferences(JSON.parse(raw));
  } catch {
    return { ...DEFAULT_INTRO_PREFERENCES };
  }
}

export function writeIntroPreferences(patch) {
  const next = sanitizeIntroPreferences({ ...readIntroPreferences(), ...(patch || {}) });
  if (typeof window !== 'undefined') {
    try {
      window.localStorage.setItem(INTRO_PREFS_STORAGE_KEY, JSON.stringify(next));
    } catch {
      // Non-fatal storage error
    }
    window.dispatchEvent(new CustomEvent(INTRO_PREFS_EVENT, { detail: next }));
    if (window.devstationDesktop?.setIntroPreferences) {
      window.devstationDesktop.setIntroPreferences(next).catch(() => {});
    }
  }
  return next;
}

export function hasSeenWebIntroInSession() {
  if (typeof window === 'undefined') return false;
  try {
    return window.sessionStorage.getItem(WEB_INTRO_SESSION_KEY) === '1';
  } catch {
    return false;
  }
}

export function markWebIntroSeenInSession() {
  if (typeof window === 'undefined') return;
  try {
    window.sessionStorage.setItem(WEB_INTRO_SESSION_KEY, '1');
  } catch {
    // Non-fatal storage error
  }
}

export function clearWebIntroSessionFlag() {
  if (typeof window === 'undefined') return;
  try {
    window.sessionStorage.removeItem(WEB_INTRO_SESSION_KEY);
  } catch {
    // Non-fatal
  }
}

export function triggerIntroReplay(detail = {}) {
  if (typeof window === 'undefined') return;
  window.dispatchEvent(new CustomEvent(INTRO_REPLAY_EVENT, { detail }));
}

export function useIntroPreferences() {
  const [preferences, setPreferences] = useState(readIntroPreferences);

  useEffect(() => {
    let active = true;
    if (isDesktopClient() && window.devstationDesktop?.getIntroPreferences) {
      window.devstationDesktop
        .getIntroPreferences()
        .then((desktopPrefs) => {
          if (!active || !desktopPrefs) return;
          const sanitized = sanitizeIntroPreferences({
            ...readIntroPreferences(),
            ...desktopPrefs,
          });
          try {
            window.localStorage.setItem(INTRO_PREFS_STORAGE_KEY, JSON.stringify(sanitized));
          } catch {
            // Non-fatal
          }
          setPreferences(sanitized);
        })
        .catch(() => {});
    }

    const onChange = (event) => {
      if (event?.detail) {
        setPreferences(sanitizeIntroPreferences(event.detail));
      } else {
        setPreferences(readIntroPreferences());
      }
    };
    window.addEventListener(INTRO_PREFS_EVENT, onChange);
    return () => {
      active = false;
      window.removeEventListener(INTRO_PREFS_EVENT, onChange);
    };
  }, []);

  const updatePreferences = useCallback((patch) => {
    const updated = writeIntroPreferences(patch);
    setPreferences(updated);
    return updated;
  }, []);

  return { preferences, updatePreferences };
}
