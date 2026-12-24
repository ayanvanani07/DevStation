const fs = require('fs');
const path = require('path');

const DEFAULT_INTRO_PREFERENCES = {
  showDesktopSplash: true,
  showWebsiteIntro: true,
  reduceIntroAnimations: false,
  disableDecorativeAnimations: false,
};

function sanitizeIntroPreferences(input) {
  const src = input && typeof input === 'object' ? input : {};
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

function getPreferencesFilePath(userDataDir) {
  return path.join(userDataDir, 'intro-preferences.json');
}

function loadIntroPreferences(userDataDir) {
  if (!userDataDir) {
    return { ...DEFAULT_INTRO_PREFERENCES };
  }
  const filePath = getPreferencesFilePath(userDataDir);
  try {
    if (!fs.existsSync(filePath)) {
      return { ...DEFAULT_INTRO_PREFERENCES };
    }
    const parsed = JSON.parse(fs.readFileSync(filePath, 'utf8'));
    return sanitizeIntroPreferences(parsed);
  } catch {
    return { ...DEFAULT_INTRO_PREFERENCES };
  }
}

function saveIntroPreferences(userDataDir, patch) {
  const current = loadIntroPreferences(userDataDir);
  const next = sanitizeIntroPreferences({ ...current, ...(patch || {}) });
  if (!userDataDir) {
    return next;
  }
  try {
    fs.mkdirSync(userDataDir, { recursive: true });
    fs.writeFileSync(getPreferencesFilePath(userDataDir), `${JSON.stringify(next, null, 2)}\n`, 'utf8');
  } catch {
    // Non-fatal persistence error in read-only test contexts
  }
  return next;
}

module.exports = {
  DEFAULT_INTRO_PREFERENCES,
  sanitizeIntroPreferences,
  loadIntroPreferences,
  saveIntroPreferences,
};
