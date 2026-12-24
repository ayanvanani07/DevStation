(function () {
  const rootEl = document.getElementById('splash-root');
  const progressPanel = document.getElementById('progress-panel');
  const errorPanel = document.getElementById('error-panel');
  const labelEl = document.getElementById('status-label');
  const detailEl = document.getElementById('status-detail');
  const errorTitleEl = document.getElementById('error-title');
  const errorMsgEl = document.getElementById('error-message');
  const versionBadgeEl = document.getElementById('version-badge');
  const retryBtn = document.getElementById('btn-retry');
  const continueBtn = document.getElementById('btn-continue');
  const quitBtn = document.getElementById('btn-quit');

  function applyState(state) {
    if (!state || typeof state !== 'object') return;

    if (rootEl) {
      rootEl.classList.toggle('is-reduced', Boolean(state.reduceAnimations));
      rootEl.classList.toggle('is-minimal-decor', Boolean(state.disableDecorative));
      rootEl.classList.toggle('is-exiting', state.stage === 'exiting');
    }

    if (versionBadgeEl && state.version) {
      versionBadgeEl.textContent = `DEVSTATION v${state.version} · LOCAL WORKSPACE`;
    }

    if (state.stage === 'error') {
      if (progressPanel) progressPanel.hidden = true;
      if (errorPanel) errorPanel.hidden = false;
      if (errorTitleEl) errorTitleEl.textContent = state.label || 'Startup Attention Required';
      if (errorMsgEl) {
        errorMsgEl.textContent =
          state.error || state.detail || 'Local DevStation Agent failed to respond in time.';
      }
      if (retryBtn) retryBtn.hidden = state.canRetry === false;
      if (continueBtn) continueBtn.hidden = state.canContinue === false;
    } else {
      if (progressPanel) progressPanel.hidden = false;
      if (errorPanel) errorPanel.hidden = true;
      if (labelEl && state.label) labelEl.textContent = state.label;
      if (detailEl && state.detail !== undefined) detailEl.textContent = state.detail || '';
    }
  }

  if (retryBtn) {
    retryBtn.addEventListener('click', () => {
      applyState({
        stage: 'booting',
        label: 'Retrying local DevStation Agent...',
        detail: 'Attempting fresh startup verification',
      });
      window.devstationSplash?.retryStartup?.();
    });
  }

  if (continueBtn) {
    continueBtn.addEventListener('click', () => {
      window.devstationSplash?.continueAnyway?.();
    });
  }

  if (quitBtn) {
    quitBtn.addEventListener('click', () => {
      window.devstationSplash?.quitApp?.();
    });
  }

  const bridge = window.devstationSplash;
  if (bridge) {
    bridge.onStatus(applyState);
    bridge.getInitialState().then(applyState).catch(() => {});
  }
})();
