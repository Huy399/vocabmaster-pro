/**
 * VocabMaster Pro — Progressive UI & Motion Runtime Controller
 * Exposes window.VocabUI for theme toggle sync, sidebar glider positioning,
 * pane entrance choreography, wave toast lifecycle, stat roll-ups,
 * cursor specular spotlight, dynamic stagger, and tactile ripples.
 */
(function (window, document) {
  'use strict';

  const STAT_IDS = ['stat-total', 'stat-due', 'stat-learning', 'stat-mastered'];
  const STAGGER_CONTAINER_IDS = [
    'quiz-options',
    'match-grid',
    'thesaurus-synonyms-grid',
    'thesaurus-antonyms-grid',
    'translator-vocab-grid',
    'vocab-table-body'
  ];
  const RIPPLE_SELECTOR = [
    '.uiv-cta-btn',
    '.uiv-ai-glow-btn',
    '.uiv-pill-btn',
    '.quiz-opt-btn',
    '.btn-rate-forgot',
    '.btn-rate-vhard',
    '.btn-rate-hard',
    '.btn-rate-good',
    '.btn-rate-easy'
  ].join(', ');

  const TOAST_DURATION_MS = 2600;
  const STAT_ANIM_DURATION_MS = 400;
  const RIPPLE_CLEANUP_MS = 650;
  const MAX_STAGGER_INDEX = 12;
  const AUDIO_WAVE_MIN_MS = 600;
  const AUDIO_WAVE_MAX_MS = 5000;
  const AUDIO_WAVE_DEFAULT_MS = 1500;
  const BURST_DURATION_MS = 650;
  const SRS_MODES = ['flashcard', 'cloze', 'spelling'];
  const VOCAB_FILTERS = ['all', 'new', 'learning', 'mastered'];

  let isSyncingTheme = false;
  let toastTimer = null;
  let audioWaveTimer = null;
  let audioWaveEndsAt = 0;
  let lastAudioWaveTriggerAt = 0;
  let activeAudioWave = null;
  let globalListenersBound = false;
  let observersBound = false;
  let resizeTimer = null;
  let spotlightRaf = 0;
  let pendingSpotlight = null;
  let sidebarResizeObserver = null;
  let themeClassObserver = null;
  let staggerObserver = null;
  const statObservers = [];
  const celebrateObservers = [];
  const statStateMap = new WeakMap();
  const burstTimers = new WeakMap();
  const burstLastAt = new WeakMap();

  function prefersReducedMotion() {
    if (document.documentElement && document.documentElement.classList.contains('uiv-lite-gpu')) {
      return true;
    }
    if (typeof window.matchMedia !== 'function') return false;
    return window.matchMedia('(prefers-reduced-motion: reduce)').matches;
  }

  /**
   * Synchronize navbar Sun/Moon checkbox state without firing a feedback loop.
   */
  function syncThemeToggle(isDark) {
    const toggle = document.getElementById('navbar-theme-toggle');
    if (!toggle) return;

    const next = Boolean(isDark);
    isSyncingTheme = true;
    try {
      if (toggle.checked !== next) {
        toggle.checked = next;
      }
      toggle.setAttribute('aria-checked', String(next));
    } finally {
      isSyncingTheme = false;
    }
  }

  /**
   * Align #sidebar-glider vertically with the active .tab-btn inside .sidebar-nav.
   */
  function updateSidebarGlider(tabName) {
    const glider = document.getElementById('sidebar-glider');
    if (!glider) return;

    const sidebar = document.querySelector('.sidebar-nav');
    if (!sidebar) {
      glider.style.opacity = '0';
      return;
    }

    let activeBtn = null;
    if (tabName) {
      activeBtn = document.getElementById('tab-btn-' + tabName);
    }
    if (!activeBtn) {
      activeBtn = sidebar.querySelector('.tab-btn.active');
    }
    if (!activeBtn) {
      glider.style.opacity = '0';
      return;
    }

    const h = activeBtn.offsetHeight;
    if (!h || glider.offsetParent === null || activeBtn.offsetParent === null) {
      glider.style.opacity = '0';
      return;
    }

    const rail = glider.parentElement;
    let y = activeBtn.offsetTop;

    if (rail && rail !== activeBtn.offsetParent) {
      if (rail.offsetParent === activeBtn.offsetParent) {
        y = activeBtn.offsetTop - rail.offsetTop;
      } else {
        const railRect = rail.getBoundingClientRect();
        const btnRect = activeBtn.getBoundingClientRect();
        y = Math.round(btnRect.top - railRect.top);
      }
    }

    const roundedY = Math.round(y);
    const roundedH = Math.round(h);
    glider.style.setProperty('--glider-y', roundedY + 'px');
    glider.style.setProperty('--glider-h', roundedH + 'px');
    glider.style.transform = 'translateY(' + roundedY + 'px)';
    glider.style.height = roundedH + 'px';
    glider.style.opacity = '1';
  }

  /**
   * Trigger clean entrance animation and child card stagger on the active tab pane.
   */
  function animatePaneEntrance(tabName) {
    const pane = tabName
      ? document.getElementById('pane-' + tabName)
      : document.querySelector('.tab-pane:not(.hidden)');
    if (!pane) return;

    const reduced = prefersReducedMotion();
    const candidates = pane.querySelectorAll('.uiv-stagger-item, .uiv-glass-card, .stats-card');

    if (reduced) {
      for (let i = 0; i < candidates.length; i++) {
        candidates[i].style.setProperty('--stagger-i', '0');
      }
      return;
    }

    const staggerEls = [];
    pane.style.animation = 'none';

    for (let i = 0; i < candidates.length; i++) {
      const el = candidates[i];
      el.style.setProperty('--stagger-i', String(Math.min(i, MAX_STAGGER_INDEX)));
      if (el.classList.contains('uiv-stagger-item')) {
        el.style.animation = 'none';
        staggerEls.push(el);
      }
    }

    void pane.offsetWidth;
    pane.style.animation = '';

    for (let i = 0; i < staggerEls.length; i++) {
      staggerEls[i].style.animation = '';
    }
  }

  /**
   * Show toast visual state, reset progress bar animation, and schedule auto-dismiss.
   */
  function showToastEffect() {
    const toast = document.getElementById('toast');
    if (!toast) return;

    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }

    toast.removeAttribute('inert');
    toast.classList.remove('translate-y-20', 'opacity-0', 'pointer-events-none');
    toast.classList.add('translate-y-0', 'opacity-100', 'uiv-toast-visible');

    const progress = toast.querySelector('.uiv-toast-progress');
    if (progress) {
      progress.style.animation = 'none';
      void progress.offsetWidth;
      progress.style.animation = '';
    }

    toastTimer = window.setTimeout(function () {
      toastTimer = null;
      dismissToast();
    }, TOAST_DURATION_MS);
  }

  /**
   * Dismiss toast cleanly and cancel any pending auto-hide timer.
   */
  function dismissToast() {
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }

    const toast = document.getElementById('toast');
    if (!toast) return;

    toast.classList.remove('uiv-toast-visible', 'translate-y-0', 'opacity-100');
    toast.classList.add('translate-y-20', 'opacity-0', 'pointer-events-none');
    toast.setAttribute('inert', '');
  }

  function bindThemeToggle() {
    const toggle = document.getElementById('navbar-theme-toggle');
    if (!toggle) return;

    syncThemeToggle(document.documentElement.classList.contains('dark'));

    if (!toggle.dataset.uivThemeBound) {
      toggle.dataset.uivThemeBound = '1';
      toggle.addEventListener('change', function () {
        if (isSyncingTheme) return;
        const nextMode = toggle.checked ? 'dark' : 'light';
        toggle.setAttribute('aria-checked', String(Boolean(toggle.checked)));
        if (typeof window.setThemeMode === 'function') {
          window.setThemeMode(nextMode);
        }
      });
    }
  }

  function triggerStatPop(el) {
    if (!el || prefersReducedMotion()) return;
    el.classList.remove('uiv-stat-pop');
    void el.offsetWidth;
    el.classList.add('uiv-stat-pop');
  }

  function animateStatElement(el, startVal, targetVal, state, observer) {
    if (state.rafId) {
      window.cancelAnimationFrame(state.rafId);
      state.rafId = 0;
    }

    if (prefersReducedMotion() || startVal === targetVal) {
      state.value = targetVal;
      state.lastWritten = String(targetVal);
      el.removeAttribute('data-uiv-animating');
      if (el.textContent.trim() !== state.lastWritten) {
        el.textContent = state.lastWritten;
        if (observer) observer.takeRecords();
      }
      return;
    }

    const startTime = (typeof performance !== 'undefined' && performance.now)
      ? performance.now()
      : Date.now();
    el.setAttribute('data-uiv-animating', '1');

    function step(now) {
      const currentNow = now || Date.now();
      const elapsed = Math.max(0, currentNow - startTime);
      const t = Math.min(1, elapsed / STAT_ANIM_DURATION_MS);
      const eased = 1 - Math.pow(1 - t, 3);
      const nextInt = t >= 1
        ? targetVal
        : Math.round(startVal + (targetVal - startVal) * eased);

      const nextText = String(nextInt);
      state.value = nextInt;
      state.lastWritten = nextText;

      if (el.textContent !== nextText) {
        el.textContent = nextText;
        if (observer) observer.takeRecords();
      }

      if (t < 1) {
        state.rafId = window.requestAnimationFrame(step);
      } else {
        state.rafId = 0;
        el.removeAttribute('data-uiv-animating');
        triggerStatPop(el);
      }
    }

    state.rafId = window.requestAnimationFrame(step);
  }

  function bindStatObservers() {
    if (typeof MutationObserver === 'undefined') return;

    for (let i = 0; i < STAT_IDS.length; i++) {
      const el = document.getElementById(STAT_IDS[i]);
      if (!el || el.dataset.uivStatBound === '1') continue;

      el.dataset.uivStatBound = '1';
      const initialRaw = (el.textContent || '').trim();
      const initialNum = /^\d+$/.test(initialRaw) ? parseInt(initialRaw, 10) : 0;
      const state = {
        value: initialNum,
        lastWritten: initialRaw || '0',
        rafId: 0
      };
      statStateMap.set(el, state);

      const observer = new MutationObserver(function () {
        const currentRaw = (el.textContent || '').trim();
        if (currentRaw === state.lastWritten) return;
        if (el.getAttribute('data-uiv-animating') === '1' && currentRaw === state.lastWritten) {
          return;
        }
        if (!/^-?\d+$/.test(currentRaw)) {
          state.lastWritten = currentRaw;
          return;
        }
        const targetVal = parseInt(currentRaw, 10);
        const startVal = Number.isFinite(state.value) ? state.value : 0;
        state.lastWritten = currentRaw;
        animateStatElement(el, startVal, targetVal, state, observer);
      });

      observer.observe(el, {
        characterData: true,
        childList: true,
        subtree: true
      });
      statObservers.push(observer);
    }
  }

  function applyStaggerToContainer(container) {
    if (!container) return;
    const reduced = prefersReducedMotion();
    const children = container.children;
    for (let i = 0; i < children.length; i++) {
      const child = children[i];
      if (!child || child.nodeType !== 1) continue;
      child.style.setProperty('--stagger-i', String(reduced ? 0 : Math.min(i, MAX_STAGGER_INDEX)));
      if (!reduced && !child.classList.contains('uiv-stagger-item')) {
        child.classList.add('uiv-stagger-item');
      }
    }
  }

  function bindStaggerObservers() {
    if (typeof MutationObserver === 'undefined') return;

    if (!staggerObserver) {
      staggerObserver = new MutationObserver(function (mutations) {
        const seen = typeof Set !== 'undefined' ? new Set() : null;
        for (let i = 0; i < mutations.length; i++) {
          const target = mutations[i].target;
          if (!target || target.nodeType !== 1) continue;
          if (seen) {
            if (seen.has(target)) continue;
            seen.add(target);
          }
          applyStaggerToContainer(target);
        }
      });
    }

    for (let i = 0; i < STAGGER_CONTAINER_IDS.length; i++) {
      const container = document.getElementById(STAGGER_CONTAINER_IDS[i]);
      if (!container || container.dataset.uivStaggerBound === '1') continue;
      container.dataset.uivStaggerBound = '1';
      applyStaggerToContainer(container);
      staggerObserver.observe(container, { childList: true });
    }
  }

  function flushSpotlight() {
    spotlightRaf = 0;
    if (!pendingSpotlight) return;
    const card = pendingSpotlight.card;
    const clientX = pendingSpotlight.clientX;
    const clientY = pendingSpotlight.clientY;
    pendingSpotlight = null;

    if (!card || !card.isConnected) return;
    const rect = card.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const xPct = Math.max(0, Math.min(100, ((clientX - rect.left) / rect.width) * 100));
    const yPct = Math.max(0, Math.min(100, ((clientY - rect.top) / rect.height) * 100));
    card.style.setProperty('--mx', xPct.toFixed(1) + '%');
    card.style.setProperty('--my', yPct.toFixed(1) + '%');
  }

  function handlePointerMove(e) {
    if (prefersReducedMotion()) return;
    if (e.pointerType === 'touch') return;
    const target = e.target;
    if (!target || typeof target.closest !== 'function') return;

    const card = target.closest('.uiv-tilt-card');
    if (!card) return;

    pendingSpotlight = {
      card: card,
      clientX: e.clientX,
      clientY: e.clientY
    };

    if (!spotlightRaf) {
      spotlightRaf = window.requestAnimationFrame(flushSpotlight);
    }
  }

  function handlePointerDown(e) {
    if (prefersReducedMotion()) return;
    if (e.pointerType === 'mouse' && e.button !== 0) return;
    const targetEl = e.target;
    if (!targetEl || typeof targetEl.closest !== 'function') return;

    const btn = targetEl.closest(RIPPLE_SELECTOR);
    if (!btn || btn.disabled || btn.getAttribute('aria-disabled') === 'true') return;

    const rect = btn.getBoundingClientRect();
    if (!rect.width || !rect.height) return;

    const size = Math.max(rect.width, rect.height) * 2;
    const hasCoords = typeof e.clientX === 'number' && typeof e.clientY === 'number' && (e.clientX !== 0 || e.clientY !== 0);
    const x = (hasCoords ? e.clientX - rect.left : rect.width / 2) - size / 2;
    const y = (hasCoords ? e.clientY - rect.top : rect.height / 2) - size / 2;

    const wave = document.createElement('span');
    wave.className = 'uiv-ripple-wave';
    wave.setAttribute('aria-hidden', 'true');
    wave.style.width = size + 'px';
    wave.style.height = size + 'px';
    wave.style.left = x + 'px';
    wave.style.top = y + 'px';

    btn.appendChild(wave);
    window.setTimeout(function () {
      if (wave.parentNode) {
        wave.parentNode.removeChild(wave);
      }
    }, RIPPLE_CLEANUP_MS);
  }

  /**
   * Sync active liquid tab indicator and CSS --tab-idx for SRS mode selector.
   */
  function syncSrsModeTabs(mode) {
    const container = document.getElementById('uiv-srs-mode-tabs');
    const select = document.getElementById('srs-mode-select');
    if (!container) return;

    const resolvedMode = mode || (select ? select.value : '') || 'flashcard';
    const tabs = container.querySelectorAll('.uiv-liquid-tab');
    let activeIndex = SRS_MODES.indexOf(resolvedMode);

    for (let i = 0; i < tabs.length; i++) {
      const tab = tabs[i];
      const isMatch = tab.getAttribute('data-srs-mode') === resolvedMode;
      tab.classList.toggle('active', isMatch);
      tab.setAttribute('aria-selected', isMatch ? 'true' : 'false');
      if (isMatch && activeIndex < 0) {
        const idxAttr = parseInt(tab.getAttribute('data-idx') || '', 10);
        activeIndex = Number.isFinite(idxAttr) ? idxAttr : i;
      }
    }

    if (activeIndex < 0 || activeIndex > 2) {
      activeIndex = 0;
    }

    container.dataset.activeIndex = String(activeIndex);
    container.style.setProperty('--tab-idx', String(activeIndex));
  }

  /**
   * Switch SRS mode from liquid segmented tab and re-render current SRS card.
   */
  function setSrsModeTab(mode) {
    if (!mode) return;
    const select = document.getElementById('srs-mode-select');
    if (select) {
      select.value = mode;
    }
    syncSrsModeTabs(mode);
    if (typeof window.renderSrsCard === 'function') {
      window.renderSrsCard();
    } else if (select) {
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
  }

  /**
   * Sync active glassmorphic tab indicator and CSS --tab-idx for Vocab status filter.
   */
  function syncVocabFilterTabs(status) {
    const container = document.getElementById('uiv-vocab-filter-tabs');
    const select = document.getElementById('vocab-filter-status');
    if (!container) return;

    const resolvedStatus = status || (select ? select.value : '') || 'all';
    const tabs = container.querySelectorAll('.uiv-glass-tab');
    let activeIndex = VOCAB_FILTERS.indexOf(resolvedStatus);

    for (let i = 0; i < tabs.length; i++) {
      const tab = tabs[i];
      const isMatch = tab.getAttribute('data-filter') === resolvedStatus;
      tab.classList.toggle('active', isMatch);
      tab.setAttribute('aria-selected', isMatch ? 'true' : 'false');
      if (isMatch && activeIndex < 0) {
        const idxAttr = parseInt(tab.getAttribute('data-idx') || '', 10);
        activeIndex = Number.isFinite(idxAttr) ? idxAttr : i;
      }
    }

    if (activeIndex < 0 || activeIndex > 3) {
      activeIndex = 0;
    }

    container.dataset.activeIndex = String(activeIndex);
    container.style.setProperty('--tab-idx', String(activeIndex));
  }

  /**
   * Switch Vocab status filter from glassmorphic tabs and re-filter the table.
   */
  function setVocabFilterTab(status) {
    if (!status) return;
    const select = document.getElementById('vocab-filter-status');
    if (select) {
      select.value = status;
    }
    syncVocabFilterTabs(status);
    if (typeof window.filterVocabTable === 'function') {
      window.filterVocabTable();
    } else if (select) {
      select.dispatchEvent(new Event('change', { bubbles: true }));
    }
  }

  function isWaveVisible(wave) {
    if (!wave || wave.nodeType !== 1 || !wave.isConnected) return false;
    if (typeof wave.closest === 'function' && wave.closest('.hidden')) return false;
    return wave.offsetParent !== null ||
      (typeof wave.getClientRects === 'function' && wave.getClientRects().length > 0);
  }

  function findFirstVisibleWave(container) {
    if (!container || typeof container.querySelectorAll !== 'function') return null;
    const waves = container.querySelectorAll('.uiv-audio-wave');
    for (let i = 0; i < waves.length; i++) {
      if (isWaveVisible(waves[i])) {
        return waves[i];
      }
    }
    return null;
  }

  function resolveAudioWaveTarget(sourceEl) {
    let sourceNode = null;
    if (typeof sourceEl === 'string') {
      try {
        sourceNode = document.querySelector(sourceEl);
      } catch (err) {
        sourceNode = null;
      }
    } else if (sourceEl && sourceEl.nodeType === 1) {
      sourceNode = sourceEl;
    }

    if (sourceNode) {
      if (sourceNode.classList.contains('uiv-audio-wave')) {
        return isWaveVisible(sourceNode) ? sourceNode : null;
      }

      const tooltipWrap = typeof sourceNode.closest === 'function'
        ? sourceNode.closest('.uiv-tooltip-wrap')
        : null;
      const immediateParent = tooltipWrap ? tooltipWrap.parentElement : sourceNode.parentElement;
      const siblingWave = findFirstVisibleWave(immediateParent);
      if (siblingWave) return siblingWave;

      const scopedContainer = typeof sourceNode.closest === 'function'
        ? sourceNode.closest('.tab-pane, .flashcard-front, .flashcard-back, #pane-reader, #pane-thesaurus, #pane-translator, #pane-srs')
        : null;
      const scopedWave = findFirstVisibleWave(scopedContainer);
      if (scopedWave) return scopedWave;

      const parentPane = typeof sourceNode.closest === 'function'
        ? sourceNode.closest('.tab-pane')
        : null;
      if (parentPane && parentPane !== scopedContainer) {
        const paneWave = findFirstVisibleWave(parentPane);
        if (paneWave) return paneWave;
      }
    }

    const activePane = document.querySelector('.tab-pane:not(.hidden)');
    if (!activePane) return null;

    if (!sourceNode && activeAudioWave && audioWaveTimer &&
        isWaveVisible(activeAudioWave) && activePane.contains(activeAudioWave)) {
      return activeAudioWave;
    }

    const flashcardInner = activePane.querySelector('#flashcard-inner');
    if (flashcardInner) {
      const faceSelector = flashcardInner.classList.contains('is-flipped')
        ? '.flashcard-back'
        : '.flashcard-front';
      const activeFace = flashcardInner.querySelector(faceSelector);
      const faceWave = findFirstVisibleWave(activeFace);
      if (faceWave) return faceWave;
    }

    return findFirstVisibleWave(activePane);
  }

  function clearAudioWaveSpeaking(exceptWave) {
    if (document.body && document.body.classList.contains('is-tts-speaking')) {
      document.body.classList.remove('is-tts-speaking');
    }
    const speakingWaves = document.querySelectorAll('.uiv-audio-wave.is-speaking');
    for (let i = 0; i < speakingWaves.length; i++) {
      if (speakingWaves[i] !== exceptWave) {
        speakingWaves[i].classList.remove('is-speaking');
      }
    }
  }

  /**
   * Activate localized TTS audio equalizer wave animation for durationMs (clamped 600-5000ms).
   */
  function triggerAudioWave(durationMs, sourceEl) {
    if (audioWaveTimer) {
      clearTimeout(audioWaveTimer);
      audioWaveTimer = null;
    }

    const raw = typeof durationMs === 'number' && Number.isFinite(durationMs)
      ? durationMs
      : AUDIO_WAVE_DEFAULT_MS;
    const clamped = Math.max(AUDIO_WAVE_MIN_MS, Math.min(AUDIO_WAVE_MAX_MS, Math.round(raw)));
    const now = Date.now();
    lastAudioWaveTriggerAt = now;
    audioWaveEndsAt = now + clamped;

    const targetWave = resolveAudioWaveTarget(sourceEl || null);
    clearAudioWaveSpeaking(targetWave);

    if (!targetWave) {
      activeAudioWave = null;
      audioWaveEndsAt = 0;
      return;
    }

    activeAudioWave = targetWave;
    targetWave.classList.add('is-speaking');

    audioWaveTimer = window.setTimeout(function () {
      audioWaveTimer = null;
      audioWaveEndsAt = 0;
      activeAudioWave = null;
      targetWave.classList.remove('is-speaking');
      clearAudioWaveSpeaking(null);
    }, clamped);
  }

  function resolveBurstWrap(targetOrSelector) {
    if (!targetOrSelector) return null;
    let el = null;
    if (typeof targetOrSelector === 'string') {
      try {
        el = document.querySelector(targetOrSelector);
      } catch (err) {
        return null;
      }
    } else if (targetOrSelector.nodeType === 1) {
      el = targetOrSelector;
    }
    if (!el) return null;
    if (el.classList.contains('uiv-burst-wrap')) return el;
    return typeof el.closest === 'function' ? el.closest('.uiv-burst-wrap') : null;
  }

  /**
   * Restart celebratory SVG burst animation on the nearest .uiv-burst-wrap container.
   */
  function triggerCelebrateBurst(targetOrSelector) {
    if (prefersReducedMotion()) return;
    const wrap = resolveBurstWrap(targetOrSelector);
    if (!wrap) return;

    const existingTimer = burstTimers.get(wrap);
    if (existingTimer) {
      clearTimeout(existingTimer);
      burstTimers.delete(wrap);
    }

    wrap.classList.remove('is-bursting');
    void wrap.offsetWidth;
    wrap.classList.add('is-bursting');
    burstLastAt.set(wrap, Date.now());

    const timerId = window.setTimeout(function () {
      burstTimers.delete(wrap);
      wrap.classList.remove('is-bursting');
    }, BURST_DURATION_MS);
    burstTimers.set(wrap, timerId);
  }

  function bindSegmentedTabSelects() {
    const srsSelect = document.getElementById('srs-mode-select');
    if (srsSelect) {
      if (!srsSelect.dataset.uivSrsBound) {
        srsSelect.dataset.uivSrsBound = '1';
        srsSelect.addEventListener('change', function () {
          syncSrsModeTabs(srsSelect.value);
        });
      }
      syncSrsModeTabs(srsSelect.value);
    } else {
      syncSrsModeTabs('flashcard');
    }

    const filterSelect = document.getElementById('vocab-filter-status');
    if (filterSelect) {
      if (!filterSelect.dataset.uivFilterBound) {
        filterSelect.dataset.uivFilterBound = '1';
        filterSelect.addEventListener('change', function () {
          syncVocabFilterTabs(filterSelect.value);
        });
      }
      syncVocabFilterTabs(filterSelect.value);
    } else {
      syncVocabFilterTabs('all');
    }
  }

  function bindCelebrateObservers() {
    if (typeof MutationObserver === 'undefined') return;

    const streakEl = document.getElementById('quiz-streak');
    if (streakEl && !streakEl.dataset.uivBurstBound) {
      streakEl.dataset.uivBurstBound = '1';
      const parseStreak = function (text) {
        const match = String(text || '').match(/\d+/);
        return match ? parseInt(match[0], 10) : 0;
      };
      let lastStreak = parseStreak(streakEl.textContent);
      const streakObserver = new MutationObserver(function () {
        const nextStreak = parseStreak(streakEl.textContent);
        if (nextStreak > lastStreak && nextStreak > 0) {
          const wrap = resolveBurstWrap(streakEl);
          if (!wrap || Date.now() - (burstLastAt.get(wrap) || 0) >= 120) {
            triggerCelebrateBurst(streakEl);
          }
        }
        lastStreak = nextStreak;
      });
      streakObserver.observe(streakEl, {
        characterData: true,
        childList: true,
        subtree: true
      });
      celebrateObservers.push(streakObserver);
    }

    const savedBadge = document.getElementById('thesaurus-saved-badge');
    if (savedBadge && !savedBadge.dataset.uivBurstBound) {
      savedBadge.dataset.uivBurstBound = '1';
      const isSavedText = function (text) {
        return String(text || '').indexOf('Đã lưu') !== -1;
      };
      const syncStrokeChecks = function (isChecked) {
        const wrap = resolveBurstWrap(savedBadge);
        const searchRoots = [savedBadge, wrap, wrap ? wrap.parentElement : null, savedBadge.parentElement];
        const seen = typeof Set !== 'undefined' ? new Set() : null;
        for (let i = 0; i < searchRoots.length; i++) {
          const root = searchRoots[i];
          if (!root) continue;
          if (root.classList && root.classList.contains('uiv-stroke-check')) {
            root.classList.toggle('is-checked', isChecked);
          }
          if (typeof root.querySelectorAll === 'function') {
            const checks = root.querySelectorAll('.uiv-stroke-check');
            for (let j = 0; j < checks.length; j++) {
              const checkEl = checks[j];
              if (seen) {
                if (seen.has(checkEl)) continue;
                seen.add(checkEl);
              }
              checkEl.classList.toggle('is-checked', isChecked);
            }
          }
        }
      };
      let wasSaved = isSavedText(savedBadge.textContent);
      syncStrokeChecks(wasSaved);
      const savedObserver = new MutationObserver(function () {
        const nowSaved = isSavedText(savedBadge.textContent);
        if (nowSaved !== wasSaved) {
          syncStrokeChecks(nowSaved);
        }
        if (nowSaved && !wasSaved) {
          const wrap = resolveBurstWrap(savedBadge);
          if (!wrap || Date.now() - (burstLastAt.get(wrap) || 0) >= 120) {
            triggerCelebrateBurst(savedBadge);
          }
        }
        wasSaved = nowSaved;
      });
      savedObserver.observe(savedBadge, {
        characterData: true,
        childList: true,
        subtree: true
      });
      celebrateObservers.push(savedObserver);
    }
  }

  function handleDocumentClick(e) {
    const targetEl = e.target;
    if (!targetEl || typeof targetEl.closest !== 'function') return;

    const speakBtn = targetEl.closest('[onclick*="speak"], .thesaurus-btn-speak');
    if (!speakBtn || speakBtn.disabled || speakBtn.getAttribute('aria-disabled') === 'true') {
      return;
    }

    const now = Date.now();
    if (now - lastAudioWaveTriggerAt < 50 && audioWaveEndsAt > now + 1600) {
      return;
    }

    triggerAudioWave(1600, speakBtn);
  }

  function handleWindowResize() {
    if (resizeTimer) {
      clearTimeout(resizeTimer);
    }
    resizeTimer = window.setTimeout(function () {
      resizeTimer = null;
      updateSidebarGlider();
    }, 80);
  }

  function bindGlobalListeners() {
    if (globalListenersBound) return;
    globalListenersBound = true;

    document.addEventListener('pointermove', handlePointerMove, { passive: true });
    document.addEventListener('pointerdown', handlePointerDown, { passive: true });
    document.addEventListener('click', handleDocumentClick, { passive: true });
    window.addEventListener('resize', handleWindowResize, { passive: true });
  }

  function bindSidebarAndThemeObservers() {
    if (!observersBound) {
      observersBound = true;

      if (typeof MutationObserver !== 'undefined') {
        themeClassObserver = new MutationObserver(function () {
          syncThemeToggle(document.documentElement.classList.contains('dark'));
        });
        themeClassObserver.observe(document.documentElement, {
          attributes: true,
          attributeFilter: ['class']
        });
      }
    }

    const sidebar = document.querySelector('.sidebar-nav');
    if (sidebar && !sidebar.dataset.uivResizeBound && typeof ResizeObserver !== 'undefined') {
      sidebar.dataset.uivResizeBound = '1';
      sidebarResizeObserver = new ResizeObserver(function () {
        updateSidebarGlider();
      });
      sidebarResizeObserver.observe(sidebar);
    }
  }

  function syncInitialGlider() {
    window.requestAnimationFrame(function () {
      updateSidebarGlider();
    });

    if (document.fonts && document.fonts.ready && typeof document.fonts.ready.then === 'function') {
      document.fonts.ready.then(function () {
        updateSidebarGlider();
      }).catch(function () {});
    }
  }

  /**
   * Idempotent initialization routine. Safe to call multiple times.
   */
  function init() {
    bindThemeToggle();
    bindSegmentedTabSelects();
    bindStatObservers();
    bindStaggerObservers();
    bindCelebrateObservers();
    bindGlobalListeners();
    bindSidebarAndThemeObservers();
    syncInitialGlider();
  }

  window.VocabUI = {
    syncThemeToggle: syncThemeToggle,
    updateSidebarGlider: updateSidebarGlider,
    animatePaneEntrance: animatePaneEntrance,
    showToastEffect: showToastEffect,
    dismissToast: dismissToast,
    setSrsModeTab: setSrsModeTab,
    syncSrsModeTabs: syncSrsModeTabs,
    setVocabFilterTab: setVocabFilterTab,
    syncVocabFilterTabs: syncVocabFilterTabs,
    triggerAudioWave: triggerAudioWave,
    triggerCelebrateBurst: triggerCelebrateBurst,
    init: init
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window, document);
