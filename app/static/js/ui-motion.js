/**
 * VocabMaster — Minimalist UI State Controller (Vertx Bento)
 * Preserves window.VocabUI contract for SRS mode tabs, Vocab status filter tabs,
 * Toast lifecycle, and theme toggle synchronization. Decorative effects are no-ops.
 */
(function (window, document) {
  'use strict';

  const TOAST_DURATION_MS = 2600;
  const SRS_MODES = ['flashcard', 'cloze', 'spelling'];
  const VOCAB_FILTERS = ['all', 'new', 'learning', 'mastered'];

  let isSyncingTheme = false;
  let toastTimer = null;
  let themeClassObserver = null;

  function noop() {}

  /**
   * Synchronize theme toggle control state without firing a feedback loop.
   */
  function syncThemeToggle(isDark) {
    const next = Boolean(isDark);
    const btn = document.getElementById('vertx-theme-toggle');
    if (btn) {
      btn.setAttribute('aria-pressed', String(next));
      btn.title = next ? 'Chuyển sang chế độ Sáng' : 'Chuyển sang chế độ Tối';
    }

    const legacyToggle = document.getElementById('navbar-theme-toggle');
    if (legacyToggle) {
      isSyncingTheme = true;
      try {
        if (legacyToggle.checked !== next) {
          legacyToggle.checked = next;
        }
        legacyToggle.setAttribute('aria-checked', String(next));
      } finally {
        isSyncingTheme = false;
      }
    }
  }

  /**
   * Show toast visual state and schedule auto-dismiss.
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
    toast.classList.add('translate-y-0', 'opacity-100');

    toastTimer = window.setTimeout(function () {
      toastTimer = null;
      dismissToast();
    }, TOAST_DURATION_MS);
  }

  /**
   * Dismiss toast cleanly and restore inert attribute.
   */
  function dismissToast() {
    if (toastTimer) {
      clearTimeout(toastTimer);
      toastTimer = null;
    }

    const toast = document.getElementById('toast');
    if (!toast) return;

    toast.classList.remove('translate-y-0', 'opacity-100');
    toast.classList.add('translate-y-20', 'opacity-0', 'pointer-events-none');
    toast.setAttribute('inert', '');
  }

  /**
   * Sync active pill state for SRS mode selector.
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
  }

  /**
   * Switch SRS mode from segmented pill tabs and re-render current SRS card.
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
   * Sync active pill state for Vocab status filter.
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
  }

  /**
   * Switch Vocab status filter from pill tabs and re-filter the table.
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

  function bindSegmentedTabSelects() {
    const srsSelect = document.getElementById('srs-mode-select');
    if (srsSelect && !srsSelect.dataset.uivTabBound) {
      srsSelect.dataset.uivTabBound = '1';
      srsSelect.addEventListener('change', function () {
        syncSrsModeTabs(srsSelect.value);
      });
    }
    syncSrsModeTabs(srsSelect ? srsSelect.value : 'flashcard');

    const vocabSelect = document.getElementById('vocab-filter-status');
    if (vocabSelect && !vocabSelect.dataset.uivTabBound) {
      vocabSelect.dataset.uivTabBound = '1';
      vocabSelect.addEventListener('change', function () {
        syncVocabFilterTabs(vocabSelect.value);
      });
    }
    syncVocabFilterTabs(vocabSelect ? vocabSelect.value : 'all');
  }

  function bindThemeObserver() {
    syncThemeToggle(document.documentElement.classList.contains('dark'));
    if (!themeClassObserver && typeof MutationObserver !== 'undefined') {
      themeClassObserver = new MutationObserver(function () {
        syncThemeToggle(document.documentElement.classList.contains('dark'));
      });
      themeClassObserver.observe(document.documentElement, {
        attributes: true,
        attributeFilter: ['class']
      });
    }
  }

  function init() {
    bindThemeObserver();
    bindSegmentedTabSelects();
  }

  window.VocabUI = {
    syncThemeToggle: syncThemeToggle,
    updateSidebarGlider: noop,
    animatePaneEntrance: noop,
    showToastEffect: showToastEffect,
    dismissToast: dismissToast,
    setSrsModeTab: setSrsModeTab,
    syncSrsModeTabs: syncSrsModeTabs,
    setVocabFilterTab: setVocabFilterTab,
    syncVocabFilterTabs: syncVocabFilterTabs,
    triggerAudioWave: noop,
    triggerCelebrateBurst: noop,
    init: init
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', init);
  } else {
    init();
  }
})(window, document);
