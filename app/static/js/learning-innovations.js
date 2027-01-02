/**
 * VocabMaster Pro — Phase 2 Learning Innovations Module
 * 1. Instant 5-Card Micro-Sprint (100% client-side on #auth-gate & .vertx-welcome-card)
 * 2. Memory Decay Bento & 90-Second Rescue
 * 3. Contextual X-Ray Hover Card & 1-Click Cloze
 * 4. Ghost-Typing Recall & Nuance Spectrum Rail
 */
(function () {
  'use strict';

  const SPRINT_STORAGE_KEY = 'vm.guestMicroSprint.v1';
  const REVIEW_DATES_KEY = 'vm.reviewDates.v1';
  const BENTO_DRAWER_KEY = 'vm.bentoDrawerOpen.v1';

  const SPRINT_DECKS = {
    ielts: {
      id: 'ielts',
      label: 'IELTS Academic',
      cards: [
        {
          word: 'resilient',
          ipa: '/rɪˈzɪliənt/',
          pos: 'adj',
          cefr_level: 'C1',
          meaning_vi: 'kiên cường, nhanh phục hồi sau biến cố',
          example_sentence: 'Resilient coastal cities redesign infrastructure to absorb seasonal floods.',
        },
        {
          word: 'ubiquitous',
          ipa: '/juːˈbɪkwɪtəs/',
          pos: 'adj',
          cefr_level: 'C1',
          meaning_vi: 'phổ biến khắp nơi, hiện diện mọi lúc',
          example_sentence: 'Contactless payment terminals have become ubiquitous across urban transit.',
        },
        {
          word: 'mitigate',
          ipa: '/ˈmɪtɪɡeɪt/',
          pos: 'verb',
          cefr_level: 'C1',
          meaning_vi: 'giảm nhẹ, làm dịu tác động xấu',
          example_sentence: 'Early warning sensors help mitigate crop loss during unexpected droughts.',
        },
        {
          word: 'pragmatic',
          ipa: '/præɡˈmætɪk/',
          pos: 'adj',
          cefr_level: 'C1',
          meaning_vi: 'thực tế, hướng tới giải pháp khả thi',
          example_sentence: 'The committee adopted a pragmatic timeline instead of waiting for ideal funding.',
        },
        {
          word: 'catalyst',
          ipa: '/ˈkætəlɪst/',
          pos: 'noun',
          cefr_level: 'B2',
          meaning_vi: 'chất xúc tác, động lực thúc đẩy thay đổi',
          example_sentence: 'Open public datasets acted as a catalyst for independent climate research.',
        },
      ],
    },
    tech: {
      id: 'tech',
      label: 'Tech & AI',
      cards: [
        {
          word: 'latency',
          ipa: '/ˈleɪtənsi/',
          pos: 'noun',
          cefr_level: 'C1',
          meaning_vi: 'độ trễ truyền tải hoặc phản hồi hệ thống',
          example_sentence: 'Moving inference closer to the user cut voice response latency in half.',
        },
        {
          word: 'deterministic',
          ipa: '/dɪˌtɜːmɪˈnɪstɪk/',
          pos: 'adj',
          cefr_level: 'C1',
          meaning_vi: 'tất định, cùng đầu vào luôn cho cùng kết quả',
          example_sentence: 'Deterministic build scripts make production releases easy to verify.',
        },
        {
          word: 'scalable',
          ipa: '/ˈskeɪləbl/',
          pos: 'adj',
          cefr_level: 'B2',
          meaning_vi: 'có khả năng mở rộng quy mô linh hoạt',
          example_sentence: 'A stateless API layer keeps the backend scalable during traffic spikes.',
        },
        {
          word: 'inference',
          ipa: '/ˈɪnfərəns/',
          pos: 'noun',
          cefr_level: 'C1',
          meaning_vi: 'suy luận; quá trình mô hình AI dự đoán đầu ra',
          example_sentence: 'Quantizing model weights speeds up on-device inference without losing accuracy.',
        },
        {
          word: 'orchestrate',
          ipa: '/ˈɔːkɪstreɪt/',
          pos: 'verb',
          cefr_level: 'C1',
          meaning_vi: 'điều phối đồng bộ nhiều tiến trình hoặc dịch vụ',
          example_sentence: 'Workflow runners orchestrate parallel checks before code reaches main.',
        },
      ],
    },
    business: {
      id: 'business',
      label: 'Business',
      cards: [
        {
          word: 'leverage',
          ipa: '/ˈlevərɪdʒ/',
          pos: 'verb',
          cefr_level: 'B2',
          meaning_vi: 'tận dụng tối đa nguồn lực sẵn có để tạo lợi thế',
          example_sentence: 'Small teams leverage automation to deliver support around the clock.',
        },
        {
          word: 'stakeholder',
          ipa: '/ˈsteɪkhəʊldə(r)/',
          pos: 'noun',
          cefr_level: 'B2',
          meaning_vi: 'bên liên quan có ảnh hưởng hoặc quyền lợi',
          example_sentence: 'Every key stakeholder signed off on the Q3 roadmap before kickoff.',
        },
        {
          word: 'benchmark',
          ipa: '/ˈbentʃmɑːk/',
          pos: 'noun',
          cefr_level: 'B2',
          meaning_vi: 'chuẩn mực đối chiếu để đo hiệu suất',
          example_sentence: 'Weekly retention became the primary benchmark for onboarding quality.',
        },
        {
          word: 'streamline',
          ipa: '/ˈstriːmlaɪn/',
          pos: 'verb',
          cefr_level: 'C1',
          meaning_vi: 'tinh gọn quy trình, loại bỏ bước rườm rà',
          example_sentence: 'Consolidating invoices helped streamline month-end reconciliation.',
        },
        {
          word: 'viable',
          ipa: '/ˈvaɪəbl/',
          pos: 'adj',
          cefr_level: 'B2',
          meaning_vi: 'khả thi, có thể vận hành bền vững',
          example_sentence: 'They tested a low-cost pilot to confirm the subscription model was viable.',
        },
      ],
    },
  };

  function safeEscape(str) {
    if (typeof window.escapeHtml === 'function') {
      return window.escapeHtml(str);
    }
    return String(str == null ? '' : str)
      .replace(/&/g, '&amp;')
      .replace(/</g, '&lt;')
      .replace(/>/g, '&gt;')
      .replace(/"/g, '&quot;')
      .replace(/'/g, '&#39;');
  }

  function isAuthLocked() {
    return document.body && document.body.classList.contains('auth-locked');
  }

  function speakClientOnly(text) {
    const clean = String(text || '').trim();
    if (!clean) return;
    // Never hit /api/* TTS when unauthenticated on #auth-gate
    if (!isAuthLocked() && typeof window.speakText === 'function') {
      window.speakText(clean);
      return;
    }
    if ('speechSynthesis' in window) {
      try {
        window.speechSynthesis.cancel();
        const utter = new SpeechSynthesisUtterance(clean);
        utter.lang = 'en-US';
        utter.rate = 0.94;
        window.speechSynthesis.speak(utter);
      } catch (_) {}
    }
  }

  function readSprintStorage() {
    try {
      const raw = localStorage.getItem(SPRINT_STORAGE_KEY);
      if (!raw) return null;
      const parsed = JSON.parse(raw);
      if (!parsed || typeof parsed !== 'object') return null;
      return {
        topic: SPRINT_DECKS[parsed.topic] ? parsed.topic : 'ielts',
        needReview: Array.isArray(parsed.needReview) ? parsed.needReview : [],
        known: Array.isArray(parsed.known) ? parsed.known : [],
        completedAt: parsed.completedAt || null,
      };
    } catch (_) {
      return null;
    }
  }

  function writeSprintStorage(payload) {
    try {
      if (!payload) {
        localStorage.removeItem(SPRINT_STORAGE_KEY);
      } else {
        localStorage.setItem(SPRINT_STORAGE_KEY, JSON.stringify(payload));
      }
    } catch (_) {}
  }

  // Per-container sprint widget instances ('auth-micro-sprint' & 'welcome-micro-sprint')
  const sprintInstances = new Map();

  function createSprintInstance(containerId, variant) {
    const stored = readSprintStorage();
    const initialTopic = (stored && stored.topic) || 'ielts';
    const inst = {
      containerId,
      variant, // 'auth' | 'welcome'
      topic: initialTopic,
      index: 0,
      flipped: false,
      animating: false,
      needReview: [],
      known: [],
      done: false,
      loading: false,
    };
    sprintInstances.set(containerId, inst);
    renderSprint(inst);
    return inst;
  }

  function persistSprintState(inst) {
    const deck = SPRINT_DECKS[inst.topic] || SPRINT_DECKS.ielts;
    const byWord = new Map(deck.cards.map((c) => [c.word, c]));
    const needReviewCards = inst.needReview.map((w) => byWord.get(w)).filter(Boolean);
    const knownCards = inst.known.map((w) => byWord.get(w)).filter(Boolean);
    if (needReviewCards.length === 0 && knownCards.length === 0) return;
    writeSprintStorage({
      topic: inst.topic,
      needReview: needReviewCards,
      known: knownCards,
      completedAt: inst.done ? new Date().toISOString() : null,
    });
  }

  function renderSprint(inst) {
    const root = document.getElementById(inst.containerId);
    if (!root) return;
    const deck = SPRINT_DECKS[inst.topic] || SPRINT_DECKS.ielts;
    const total = deck.cards.length;

    const chipsHtml = Object.values(SPRINT_DECKS)
      .map((d) => {
        const active = d.id === inst.topic;
        return `<button type="button" class="vm-sprint-chip${active ? ' is-active' : ''}" data-sprint-action="topic" data-topic="${safeEscape(d.id)}" aria-pressed="${active ? 'true' : 'false'}">${safeEscape(d.label)}</button>`;
      })
      .join('');

    let bodyHtml = '';
    if (inst.done) {
      const needCount = inst.needReview.length;
      const knownCount = inst.known.length;
      const saveWordsCount = needCount > 0 ? needCount : total;
      const summaryCta = inst.variant === 'welcome'
        ? `<button type="button" class="vertx-btn-primary py-2 px-4 text-xs" data-sprint-action="sync-now">Lưu ${saveWordsCount} từ vào kho ngay</button>`
        : `<p class="vm-sprint-summary-hint">Đăng nhập Google bên dưới để đồng bộ <strong>${saveWordsCount} từ</strong> này vào kho học cá nhân.</p>`;

      bodyHtml = `
        <div class="vm-sprint-summary" role="status" aria-live="polite">
          <div class="vm-sprint-summary-top">
            <span class="vertx-badge vertx-badge-emerald">Hoàn thành 5/5 thẻ</span>
            <span class="vertx-muted tabular-nums">${needCount} cần học · ${knownCount} đã biết</span>
          </div>
          <p class="vm-sprint-summary-title">Bạn vừa khởi động 5 từ ${safeEscape(deck.label)} đầu tiên</p>
          ${summaryCta}
          <div class="vm-sprint-summary-actions">
            <button type="button" class="vertx-chip text-xs" data-sprint-action="restart">Học thử bộ khác</button>
          </div>
        </div>
      `;
    } else {
      const remaining = deck.cards.slice(inst.index, inst.index + 3);
      const cardsHtml = remaining
        .map((card, depth) => {
          const isTop = depth === 0;
          const isFlipped = isTop && inst.flipped;
          return `
            <article class="vm-sprint-card${isFlipped ? ' is-flipped' : ''}" data-depth="${depth}" style="--depth: ${depth};" ${isTop ? '' : 'aria-hidden="true"'}>
              <div class="vm-sprint-card-head">
                <div class="flex items-center gap-1.5 flex-wrap">
                  <span class="vertx-badge vertx-cefr-c">${safeEscape(card.cefr_level)}</span>
                  <span class="vertx-badge vertx-badge-neutral">${safeEscape(card.pos)}</span>
                </div>
                <span class="vertx-muted tabular-nums text-xs font-semibold">${inst.index + 1} / ${total}</span>
              </div>
              <div class="vm-sprint-card-main">
                <div class="flex items-center justify-between gap-2">
                  <div class="min-w-0">
                    <div class="vm-sprint-word">${safeEscape(card.word)}</div>
                    <div class="vm-sprint-ipa">${safeEscape(card.ipa)}</div>
                  </div>
                  ${isTop ? `<button type="button" class="vertx-nav-circle vm-sprint-speak" data-sprint-action="speak" data-word="${safeEscape(card.word)}" aria-label="Nghe phát âm ${safeEscape(card.word)}"><i data-lucide="volume-2" class="w-4 h-4"></i></button>` : ''}
                </div>
                ${isFlipped ? `
                  <div class="vm-sprint-reveal">
                    <p class="vm-sprint-meaning">${safeEscape(card.meaning_vi)}</p>
                    <p class="vm-sprint-example">&ldquo;${safeEscape(card.example_sentence)}&rdquo;</p>
                  </div>
                ` : `
                  <button type="button" class="vm-sprint-flip-hint" data-sprint-action="flip">Chạm để lật xem nghĩa &amp; câu ví dụ</button>
                `}
              </div>
            </article>
          `;
        })
        .reverse()
        .join('');

      bodyHtml = `
        <div class="vm-sprint-stack" aria-busy="${inst.loading ? 'true' : 'false'}" aria-live="polite">
          ${cardsHtml}
        </div>
        <div class="vm-sprint-controls">
          <button type="button" class="vm-sprint-btn vm-sprint-btn--review" data-sprint-action="classify" data-choice="review">Cần học</button>
          <button type="button" class="vm-sprint-btn vm-sprint-btn--flip" data-sprint-action="flip" aria-pressed="${inst.flipped ? 'true' : 'false'}">${inst.flipped ? 'Ẩn nghĩa' : 'Lật thẻ'}</button>
          <button type="button" class="vm-sprint-btn vm-sprint-btn--known" data-sprint-action="classify" data-choice="known">Đã biết</button>
        </div>
      `;
    }

    root.innerHTML = `
      <div class="vm-sprint-header">
        <span class="vm-sprint-kicker">Học thử nhanh · 5 thẻ</span>
        <div class="vm-sprint-chips" role="group" aria-label="Chọn chủ đề học thử">${chipsHtml}</div>
      </div>
      ${bodyHtml}
    `;

    if (typeof window.refreshIcons === 'function') {
      window.refreshIcons(root);
    }
  }

  function handleSprintClick(e) {
    const btn = e.target.closest('[data-sprint-action]');
    if (!btn) return;
    const root = btn.closest('.vm-sprint');
    if (!root) return;
    const inst = sprintInstances.get(root.id);
    if (!inst) return;

    const action = btn.getAttribute('data-sprint-action');
    if (action === 'topic') {
      const nextTopic = btn.getAttribute('data-topic');
      if (!SPRINT_DECKS[nextTopic]) return;
      inst.topic = nextTopic;
      inst.index = 0;
      inst.flipped = false;
      inst.needReview = [];
      inst.known = [];
      inst.done = false;
      inst.animating = false;
      renderSprint(inst);
      return;
    }

    if (action === 'speak') {
      e.stopPropagation();
      speakClientOnly(btn.getAttribute('data-word'));
      return;
    }

    if (action === 'flip') {
      if (inst.done || inst.animating) return;
      inst.flipped = !inst.flipped;
      renderSprint(inst);
      return;
    }

    if (action === 'restart') {
      const keys = Object.keys(SPRINT_DECKS);
      const nextIdx = (keys.indexOf(inst.topic) + 1) % keys.length;
      inst.topic = keys[nextIdx];
      inst.index = 0;
      inst.flipped = false;
      inst.needReview = [];
      inst.known = [];
      inst.done = false;
      renderSprint(inst);
      return;
    }

    if (action === 'sync-now') {
      syncPendingSprintWords();
      return;
    }

    if (action === 'classify') {
      if (inst.done || inst.animating) return;
      const choice = btn.getAttribute('data-choice');
      const deck = SPRINT_DECKS[inst.topic] || SPRINT_DECKS.ielts;
      const current = deck.cards[inst.index];
      if (!current) return;

      if (choice === 'known') {
        if (!inst.known.includes(current.word)) inst.known.push(current.word);
      } else {
        if (!inst.needReview.includes(current.word)) inst.needReview.push(current.word);
      }

      const topCard = root.querySelector('.vm-sprint-card[data-depth="0"]');
      const reducedMotion = window.matchMedia && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
      const finishAdvance = () => {
        inst.animating = false;
        inst.index += 1;
        inst.flipped = false;
        if (inst.index >= deck.cards.length) {
          inst.done = true;
        }
        persistSprintState(inst);
        renderSprint(inst);
      };

      if (topCard && !reducedMotion) {
        inst.animating = true;
        topCard.classList.add(choice === 'known' ? 'is-fly-right' : 'is-fly-left');
        setTimeout(finishAdvance, 210);
      } else {
        finishAdvance();
      }
    }
  }

  function setAuthGateLoading(loading, label) {
    const skel = document.getElementById('auth-gate-skeleton');
    const sprintEl = document.getElementById('auth-micro-sprint');
    const isBusy = Boolean(loading);
    if (skel) {
      skel.classList.toggle('hidden', !isBusy);
      skel.setAttribute('aria-busy', isBusy ? 'true' : 'false');
    }
    if (sprintEl) {
      const stack = sprintEl.querySelector('.vm-sprint-stack');
      if (stack) stack.setAttribute('aria-busy', isBusy ? 'true' : 'false');
    }
    const labelEl = document.getElementById('auth-gate-skeleton-label');
    if (labelEl && label) {
      labelEl.textContent = String(label);
    }
  }

  function getPendingSprintWords() {
    const stored = readSprintStorage();
    if (!stored) return [];
    const selected = stored.needReview.length > 0 ? stored.needReview : stored.known;
    return Array.isArray(selected) ? selected : [];
  }

  function checkPendingSprintSync() {
    const banner = document.getElementById('sprint-sync-banner');
    if (!banner) return;
    if (isAuthLocked()) {
      banner.classList.add('hidden');
      return;
    }
    const pending = getPendingSprintWords();
    if (pending.length === 0) {
      banner.classList.add('hidden');
      return;
    }
    const countEl = document.getElementById('sprint-sync-count');
    if (countEl) countEl.textContent = String(pending.length);
    banner.classList.remove('hidden');
    if (typeof window.refreshIcons === 'function') {
      window.refreshIcons(banner);
    }
  }

  async function syncPendingSprintWords() {
    if (isAuthLocked()) return;
    const pending = getPendingSprintWords();
    if (pending.length === 0) {
      dismissPendingSprintSync();
      return;
    }
    const syncBtn = document.getElementById('sprint-sync-confirm-btn');
    if (syncBtn) syncBtn.disabled = true;

    const fetcher = typeof window.authFetch === 'function' ? window.authFetch : window.fetch;
    try {
      const res = await fetcher('/api/words/batch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          words: pending.map((w) => ({
            word: w.word,
            ipa: w.ipa || '',
            pos: w.pos || 'word',
            meaning_vi: w.meaning_vi || '',
            example_sentence: w.example_sentence || '',
            cefr_level: w.cefr_level || 'B2',
          })),
        }),
      });
      if (res.ok) {
        writeSprintStorage(null);
        dismissPendingSprintSync();
        if (typeof window.loadWords === 'function') await window.loadWords();
        if (typeof window.loadStats === 'function') await window.loadStats();
        if (typeof window.showToast === 'function') {
          window.showToast(`Đã đồng bộ ${pending.length} từ học thử vào kho từ vựng!`);
        }
      } else if (typeof window.showToast === 'function') {
        window.showToast('Không thể đồng bộ từ học thử lúc này. Vui lòng thử lại.');
      }
    } catch (_) {
      if (typeof window.showToast === 'function') {
        window.showToast('Lỗi kết nối khi đồng bộ từ học thử.');
      }
    } finally {
      if (syncBtn) syncBtn.disabled = false;
    }
  }

  function dismissPendingSprintSync() {
    writeSprintStorage(null);
    const banner = document.getElementById('sprint-sync-banner');
    if (banner) banner.classList.add('hidden');
  }

  // =========================================================================
  // Feature 2: Memory Decay Bento & 90-Second Rescue
  // =========================================================================
  const rescueState = {
    active: false,
    words: [],
    total: 0,
    startedAt: 0,
    rescuedIds: new Set(),
  };

  function getAppWords() {
    try {
      if (typeof state !== 'undefined' && Array.isArray(state.words)) {
        return state.words;
      }
    } catch (_) {}
    return [];
  }

  function toLocalDateKey(d) {
    const dt = d instanceof Date ? d : new Date(d);
    if (Number.isNaN(dt.getTime())) return '';
    const y = dt.getFullYear();
    const m = String(dt.getMonth() + 1).padStart(2, '0');
    const day = String(dt.getDate()).padStart(2, '0');
    return `${y}-${m}-${day}`;
  }

  function readReviewDatesMap() {
    try {
      const raw = localStorage.getItem(REVIEW_DATES_KEY);
      if (!raw) return {};
      const parsed = JSON.parse(raw);
      return parsed && typeof parsed === 'object' ? parsed : {};
    } catch (_) {
      return {};
    }
  }

  function recordReviewActivity(wordId) {
    const map = readReviewDatesMap();
    const today = toLocalDateKey(new Date());
    if (today) {
      map[today] = (Number(map[today]) || 0) + 1;
      // Keep last 30 days only
      const keys = Object.keys(map).sort();
      while (keys.length > 30) {
        delete map[keys.shift()];
      }
      try {
        localStorage.setItem(REVIEW_DATES_KEY, JSON.stringify(map));
      } catch (_) {}
    }
    if (wordId != null) {
      rescueState.rescuedIds.add(wordId);
    }
    renderMemoryDecayBento();
  }

  function computeRetrievability(w, nowMs) {
    const now = nowMs || Date.now();
    const rawTs = w.last_reviewed_at || w.created_at || '';
    const parsedTs = rawTs ? Date.parse(rawTs) : NaN;
    const elapsedHours = Number.isNaN(parsedTs)
      ? 24
      : Math.max(0.5, (now - parsedTs) / 3600000);

    const stabilityDays =
      typeof w.stability === 'number' && !Number.isNaN(w.stability) && w.stability > 0
        ? w.stability
        : Math.max(
            0.35,
            (Number(w.interval) || 1) *
              (w.status === 'mastered' ? 2.2 : w.status === 'learning' ? 0.9 : 0.35)
          );
    const stabilityHours = Math.max(6, stabilityDays * 24);
    const r = Math.exp(-elapsedHours / stabilityHours);
    return Math.max(0.05, Math.min(1, r));
  }

  function getDecayCandidates(words, maxItems) {
    const cap = maxItems || 8;
    const now = Date.now();
    return (words || [])
      .map((w) => ({ word: w, retrievability: computeRetrievability(w, now) }))
      .sort((a, b) => a.retrievability - b.retrievability)
      .slice(0, cap);
  }

  function getDurabilityTier(r) {
    if (r < 0.45) return 'critical';
    if (r < 0.72) return 'warn';
    return 'strong';
  }

  function renderStreakGrid(words) {
    const gridEl = document.getElementById('bento-streak-grid');
    const countEl = document.getElementById('bento-streak-count');
    if (!gridEl) return;

    const activity = Object.assign({}, readReviewDatesMap());
    (words || []).forEach((w) => {
      const ts = w.last_reviewed_at || w.created_at;
      if (!ts) return;
      const key = toLocalDateKey(ts);
      if (key) activity[key] = (Number(activity[key]) || 0) + 1;
    });

    const cells = [];
    const today = new Date();
    let streakDays = 0;
    let streakBroken = false;

    for (let offset = 13; offset >= 0; offset--) {
      const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
      const key = toLocalDateKey(d);
      const cnt = Number(activity[key]) || 0;
      const level = cnt === 0 ? 0 : cnt <= 2 ? 1 : cnt <= 5 ? 2 : 3;
      const label = `${d.getDate()}/${d.getMonth() + 1}: ${cnt} lượt`;
      cells.push(
        `<span class="vm-streak-cell" data-level="${level}" title="${safeEscape(label)}" aria-label="${safeEscape(label)}"></span>`
      );
    }

    for (let offset = 0; offset < 14; offset++) {
      const d = new Date(today.getFullYear(), today.getMonth(), today.getDate() - offset);
      const key = toLocalDateKey(d);
      if ((Number(activity[key]) || 0) > 0) {
        if (!streakBroken) streakDays += 1;
      } else if (offset > 0) {
        streakBroken = true;
      }
    }

    gridEl.innerHTML = cells.join('');
    if (countEl) {
      countEl.textContent = `${streakDays} ngày`;
    }
    return streakDays;
  }

  function renderCefrDistribution(words) {
    const barsEl = document.getElementById('bento-cefr-bars');
    const buckets = [
      { id: 'A', label: 'A1–A2', count: 0, cls: 'vm-cefr-fill--a' },
      { id: 'B1', label: 'B1', count: 0, cls: 'vm-cefr-fill--b1' },
      { id: 'B2', label: 'B2', count: 0, cls: 'vm-cefr-fill--b2' },
      { id: 'C', label: 'C1–C2', count: 0, cls: 'vm-cefr-fill--c' },
    ];

    (words || []).forEach((w) => {
      const lvl = String(w.cefr_level || 'B1').trim().toUpperCase();
      if (lvl.startsWith('A')) buckets[0].count += 1;
      else if (lvl === 'B1') buckets[1].count += 1;
      else if (lvl.startsWith('B')) buckets[2].count += 1;
      else if (lvl.startsWith('C')) buckets[3].count += 1;
      else buckets[1].count += 1;
    });

    const wordCount = (words || []).length;
    const total = Math.max(1, wordCount);
    if (barsEl) {
      barsEl.innerHTML = buckets
        .map((b) => {
          const ratio = wordCount > 0 ? Math.max(b.count > 0 ? 0.08 : 0, b.count / total) : 0;
          const pct = wordCount > 0 ? Math.round((b.count / total) * 100) : 0;
          return `
            <div class="vm-cefr-row">
              <span class="vm-cefr-tag">${safeEscape(b.label)}</span>
              <div class="vm-cefr-track" aria-hidden="true">
                <div class="vm-cefr-fill ${b.cls}" style="transform: scaleX(${ratio.toFixed(3)});"></div>
              </div>
              <span class="vm-cefr-val tabular-nums">${b.count} <span class="opacity-65">(${pct}%)</span></span>
            </div>
          `;
        })
        .join('');
    }

    if (wordCount === 0) return { topLabel: '', topPct: 0 };
    let dominant = buckets[0];
    buckets.forEach((b) => {
      if (b.count > dominant.count) dominant = b;
    });
    return {
      topLabel: dominant.count > 0 ? dominant.label : '',
      topPct: dominant.count > 0 ? Math.round((dominant.count / wordCount) * 100) : 0,
    };
  }

  const bentoDrawerState = {
    open: false,
    restoredFromStorage: false,
    activeTab: 'flashcards',
  };

  function readStoredDrawerOpen() {
    try {
      return localStorage.getItem(BENTO_DRAWER_KEY) === '1';
    } catch (_) {
      return false;
    }
  }

  function writeStoredDrawerOpen(isOpen) {
    try {
      localStorage.setItem(BENTO_DRAWER_KEY, isOpen ? '1' : '0');
    } catch (_) {}
  }

  function setBentoDrawerOpen(isOpen, opts) {
    const options = opts || {};
    bentoDrawerState.open = Boolean(isOpen);
    if (options.persist) {
      writeStoredDrawerOpen(bentoDrawerState.open);
    }

    const drawer = document.getElementById('vertx-kpi-strip');
    const toggleBtn = document.getElementById('btn-toggle-bento-drawer');
    const shouldShow = bentoDrawerState.open && bentoDrawerState.activeTab === 'flashcards';

    if (drawer) {
      drawer.classList.toggle('hidden', !shouldShow);
      drawer.classList.toggle('is-drawer-open', shouldShow);
      drawer.setAttribute('aria-hidden', shouldShow ? 'false' : 'true');
    }
    if (toggleBtn) {
      toggleBtn.setAttribute('aria-expanded', shouldShow ? 'true' : 'false');
      toggleBtn.classList.toggle('is-open', shouldShow);
    }
    if (options.restoreFocus && toggleBtn && typeof toggleBtn.focus === 'function') {
      try { toggleBtn.focus(); } catch (_) {}
    }
  }

  function syncTabHudVisibility(tabName) {
    bentoDrawerState.activeTab = tabName || 'flashcards';
    const isFlashcards = bentoDrawerState.activeTab === 'flashcards';
    const hud = document.getElementById('vm-compact-hud');
    if (hud) {
      hud.classList.toggle('hidden', !isFlashcards);
    }
    setBentoDrawerOpen(bentoDrawerState.open, { persist: false });
  }

  function renderCompactHud(words, rescueCount, streakDays, cefrSummary) {
    const total = (words || []).length;
    const dueEl = document.getElementById('stat-due');
    const dueCount = dueEl ? parseInt(dueEl.textContent, 10) || 0 : 0;

    const hudRescueBtn = document.getElementById('btn-hud-rescue');
    const hudRescueLabel = document.getElementById('hud-rescue-label');
    if (hudRescueBtn && hudRescueLabel) {
      if (total > 0 && rescueCount > 0) {
        hudRescueLabel.textContent = `Cứu ${rescueCount} từ sắp quên (90s)`;
        hudRescueBtn.dataset.mode = 'rescue';
        hudRescueBtn.setAttribute('aria-label', `Cứu ${rescueCount} từ sắp quên trong 90 giây`);
        hudRescueBtn.classList.remove('hidden');
      } else if (total > 0 && dueCount > 0) {
        hudRescueLabel.textContent = `${dueCount} từ đến hạn`;
        hudRescueBtn.dataset.mode = 'srs';
        hudRescueBtn.setAttribute('aria-label', `Ôn ${dueCount} từ đến hạn`);
        hudRescueBtn.classList.remove('hidden');
      } else {
        hudRescueBtn.classList.add('hidden');
      }
    }

    const streakChip = document.getElementById('hud-streak-chip');
    const streakLabel = document.getElementById('hud-streak-label');
    if (streakChip && streakLabel) {
      if (total > 0) {
        streakLabel.textContent = `${streakDays} ngày`;
        streakChip.setAttribute('aria-label', `Chuỗi học ${streakDays} ngày liên tiếp`);
        streakChip.classList.remove('hidden');
      } else {
        streakChip.classList.add('hidden');
      }
    }

    const vocabCountEl = document.getElementById('hud-vocab-count');
    const vocabCefrEl = document.getElementById('hud-vocab-cefr');
    const vocabChip = document.getElementById('hud-vocab-chip');
    if (vocabCountEl) {
      vocabCountEl.textContent = `${total} từ`;
    }
    if (vocabCefrEl) {
      if (total > 0 && cefrSummary && cefrSummary.topLabel) {
        vocabCefrEl.textContent = `(${cefrSummary.topLabel} ${cefrSummary.topPct}%)`;
        vocabCefrEl.classList.remove('hidden');
      } else {
        vocabCefrEl.textContent = '';
        vocabCefrEl.classList.add('hidden');
      }
    }
    if (vocabChip) {
      const label = total > 0 && cefrSummary && cefrSummary.topLabel
        ? `Mở kho từ vựng: ${total} từ, chủ đạo ${cefrSummary.topLabel} ${cefrSummary.topPct}%`
        : `Mở kho từ vựng: ${total} từ`;
      vocabChip.setAttribute('aria-label', label);
    }

    // Drawer defaults closed on 0-word load; restore persisted user preference only when > 0 words
    if (total === 0) {
      if (!bentoDrawerState.restoredFromStorage) {
        setBentoDrawerOpen(false, { persist: false });
      }
    } else if (!bentoDrawerState.restoredFromStorage) {
      bentoDrawerState.restoredFromStorage = true;
      setBentoDrawerOpen(readStoredDrawerOpen(), { persist: false });
    }
  }

  function renderMemoryDecayBento() {
    const words = getAppWords();
    const listEl = document.getElementById('memory-decay-list');
    const rescueBtn = document.getElementById('btn-rescue-90s');
    const rescueBtnLabel = document.getElementById('btn-rescue-90s-label');

    const candidates = getDecayCandidates(words, 8);
    const rescueCount = candidates.length;

    if (rescueBtn && rescueBtnLabel) {
      if (rescueCount > 0) {
        rescueBtnLabel.textContent = `Cứu ${rescueCount} từ sắp quên (90 giây)`;
        rescueBtn.setAttribute('aria-label', `Cứu ${rescueCount} từ sắp quên trong 90 giây`);
        rescueBtn.dataset.mode = 'rescue';
      } else {
        rescueBtnLabel.textContent = 'Ôn tập ngay';
        rescueBtn.setAttribute('aria-label', 'Ôn tập ngay');
        rescueBtn.dataset.mode = 'srs';
      }
    }

    if (listEl) {
      if (candidates.length === 0) {
        listEl.innerHTML =
          '<p class="vm-decay-empty">Thêm từ vựng hoặc lưu từ học thử để kích hoạt radar độ bền trí nhớ Ebbinghaus.</p>';
      } else {
        listEl.innerHTML = candidates
          .map(({ word, retrievability }) => {
            const pct = Math.round(retrievability * 100);
            const tier = getDurabilityTier(retrievability);
            const isRescued = rescueState.rescuedIds.has(word.id);
            const safeW = safeEscape(word.word || '');
            return `
              <button type="button" class="vm-decay-pill${isRescued ? ' is-rescued' : ''}" data-tier="${tier}" data-rescue-word-id="${Number(word.id) || 0}" aria-label="Cứu từ ${safeW}, độ bền trí nhớ ${pct}%">
                <span class="vm-decay-pill-top">
                  <span class="vm-decay-dot" aria-hidden="true"></span>
                  <span class="vm-decay-word">${safeW}</span>
                  <span class="vm-decay-pct tabular-nums">${pct}%</span>
                </span>
                <span class="vm-decay-bar-track" aria-hidden="true">
                  <span class="vm-decay-bar-fill" style="transform: scaleX(${retrievability.toFixed(3)});"></span>
                </span>
              </button>
            `;
          })
          .join('');
      }
    }

    const streakDays = renderStreakGrid(words) || 0;
    const cefrSummary = renderCefrDistribution(words);
    renderCompactHud(words, rescueCount, streakDays, cefrSummary);
  }

  function updateRescueBanner() {
    const banner = document.getElementById('srs-rescue-banner');
    const textEl = document.getElementById('srs-rescue-text');
    if (!banner) return;
    if (!rescueState.active) {
      banner.classList.add('hidden');
      return;
    }
    const idx = typeof state !== 'undefined' ? Number(state.srsIndex) || 0 : 0;
    const total = rescueState.total || rescueState.words.length;
    const remain = Math.max(0, total - idx);
    if (textEl) {
      textEl.textContent = `Phiên cứu từ 90 giây · Còn ${remain}/${total} từ sắp quên`;
    }
    banner.classList.remove('hidden');
  }

  function startRescueSession(focusWordId) {
    const words = getAppWords();
    const candidates = getDecayCandidates(words, 8).map((c) => c.word);
    if (candidates.length === 0) {
      if (typeof window.switchTab === 'function') window.switchTab('srs');
      return;
    }
    if (focusWordId) {
      const idx = candidates.findIndex((w) => Number(w.id) === Number(focusWordId));
      if (idx > 0) {
        const [picked] = candidates.splice(idx, 1);
        candidates.unshift(picked);
      }
    }
    rescueState.active = true;
    rescueState.words = candidates.slice();
    rescueState.total = candidates.length;
    rescueState.startedAt = Date.now();

    if (typeof window.switchTab === 'function') {
      window.switchTab('srs');
    }
  }

  function consumeActiveRescueQueue() {
    if (!rescueState.active || rescueState.words.length === 0) {
      updateRescueBanner();
      return null;
    }
    updateRescueBanner();
    return rescueState.words.slice();
  }

  function onSrsCardReviewed() {
    if (!rescueState.active) return;
    const idx = typeof state !== 'undefined' ? Number(state.srsIndex) || 0 : 0;
    if (idx >= rescueState.total) {
      const rescuedTotal = rescueState.total;
      rescueState.active = false;
      rescueState.words = [];
      updateRescueBanner();
      renderMemoryDecayBento();
      if (typeof window.showToast === 'function') {
        window.showToast(`Hoàn thành phiên cứu ${rescuedTotal} từ trong 90 giây!`);
      }
    } else {
      updateRescueBanner();
    }
  }

  function exitRescueSession() {
    rescueState.active = false;
    rescueState.words = [];
    rescueState.total = 0;
    updateRescueBanner();
    if (typeof window.initSrsSession === 'function') {
      window.initSrsSession();
    }
  }

  function handleBentoClicks(e) {
    const toggleBtn = e.target.closest('#btn-toggle-bento-drawer');
    if (toggleBtn) {
      bentoDrawerState.restoredFromStorage = true;
      setBentoDrawerOpen(!bentoDrawerState.open, { persist: true });
      return;
    }
    const pill = e.target.closest('[data-rescue-word-id]');
    if (pill) {
      const wid = Number(pill.getAttribute('data-rescue-word-id')) || 0;
      startRescueSession(wid);
      return;
    }
    const rescueBtn = e.target.closest('#btn-rescue-90s, #btn-hud-rescue');
    if (rescueBtn) {
      if (rescueBtn.dataset.mode === 'rescue') {
        startRescueSession();
      } else if (typeof window.switchTab === 'function') {
        window.switchTab('srs');
      }
      return;
    }
    if (e.target.closest('#srs-rescue-exit-btn')) {
      exitRescueSession();
    }
  }

  function handleBentoDrawerKeydown(e) {
    if (e.key !== 'Escape' || !bentoDrawerState.open) return;
    const drawer = document.getElementById('vertx-kpi-strip');
    if (!drawer || drawer.classList.contains('hidden')) return;
    const active = document.activeElement;
    if (active && drawer.contains(active)) {
      e.preventDefault();
      e.stopPropagation();
      setBentoDrawerOpen(false, { persist: true, restoreFocus: true });
    }
  }

  // =========================================================================
  // Feature 3: Contextual X-Ray Hover Card & 1-Click Cloze (Reader)
  // =========================================================================
  const xrayState = {
    open: false,
    pinned: false,
    anchorEl: null,
    openTimer: null,
    closeTimer: null,
    suppressNextFocus: false,
  };

  function isXRayOpen() {
    const card = document.getElementById('xray-hover-card');
    return Boolean(card && !card.classList.contains('hidden'));
  }

  function clearXRayTimers() {
    if (xrayState.openTimer) {
      clearTimeout(xrayState.openTimer);
      xrayState.openTimer = null;
    }
    if (xrayState.closeTimer) {
      clearTimeout(xrayState.closeTimer);
      xrayState.closeTimer = null;
    }
  }

  function positionXRayCard(anchorEl) {
    const card = document.getElementById('xray-hover-card');
    if (!card) return;
    if (window.innerWidth < 640) {
      // Mobile < 640px: CSS docks as sleek <=220px Bottom Sheet
      card.style.left = '';
      card.style.top = '';
      card.dataset.placement = 'sheet';
      return;
    }
    if (!anchorEl || typeof anchorEl.getBoundingClientRect !== 'function') return;
    const rect = anchorEl.getBoundingClientRect();
    const margin = 12;
    const cardW = Math.min(370, window.innerWidth - margin * 2);
    const cardH = card.offsetHeight || 220;

    let left = rect.left + rect.width / 2 - cardW / 2;
    left = Math.max(margin, Math.min(left, window.innerWidth - cardW - margin));

    let top = rect.top - cardH - 10;
    let placement = 'top';
    if (top < margin) {
      top = Math.min(window.innerHeight - cardH - margin, rect.bottom + 10);
      placement = 'bottom';
    }
    card.style.left = `${Math.round(left)}px`;
    card.style.top = `${Math.round(Math.max(margin, top))}px`;
    card.dataset.placement = placement;
  }

  function openXRayForElement(anchorEl, opts) {
    const card = document.getElementById('xray-hover-card');
    if (!card || !anchorEl) return;
    clearXRayTimers();
    if (xrayState.anchorEl && xrayState.anchorEl !== anchorEl) {
      xrayState.anchorEl.classList.remove('is-xray-active');
    }
    xrayState.anchorEl = anchorEl;
    xrayState.open = true;
    if (opts && opts.pinned) xrayState.pinned = true;
    anchorEl.classList.add('is-xray-active');
    card.classList.remove('hidden');
    positionXRayCard(anchorEl);
    requestAnimationFrame(() => positionXRayCard(anchorEl));
  }

  function closeXRayCard(restoreFocus) {
    clearXRayTimers();
    const card = document.getElementById('xray-hover-card');
    const focusInsideCard = Boolean(card && document.activeElement && card.contains(document.activeElement));
    const wasPinned = xrayState.pinned;
    if (card) card.classList.add('hidden');
    const prevAnchor = xrayState.anchorEl;
    if (prevAnchor) prevAnchor.classList.remove('is-xray-active');
    xrayState.open = false;
    xrayState.pinned = false;
    xrayState.anchorEl = null;
    if (restoreFocus && prevAnchor && (wasPinned || focusInsideCard) && typeof prevAnchor.focus === 'function') {
      xrayState.suppressNextFocus = true;
      try { prevAnchor.focus(); } catch (_) {}
      setTimeout(() => { xrayState.suppressNextFocus = false; }, 0);
    }
  }

  function scheduleXRayClose() {
    if (xrayState.pinned) return;
    if (xrayState.closeTimer) clearTimeout(xrayState.closeTimer);
    xrayState.closeTimer = setTimeout(() => {
      closeXRayCard(false);
    }, 220);
  }

  function updateXRaySynonyms(word) {
    const synBox = document.getElementById('xray-synonyms');
    if (!synBox) return;
    const clean = String(word || '').trim().toLowerCase();
    let syns = [];
    const words = getAppWords();
    const match = words.find((w) => String(w.word || '').toLowerCase() === clean);
    if (match && Array.isArray(match.synonyms) && match.synonyms.length > 0) {
      syns = match.synonyms.slice(0, 2);
    }
    if (syns.length === 0) {
      synBox.innerHTML = '';
      synBox.classList.add('hidden');
      return;
    }
    synBox.innerHTML =
      '<span class="vertx-muted text-xs font-semibold">Đồng nghĩa:</span>' +
      syns
        .map(
          (s) =>
            `<button type="button" class="vertx-badge vertx-badge-emerald cursor-pointer" data-xray-speak="${safeEscape(s)}" aria-label="Nghe phát âm ${safeEscape(s)}">${safeEscape(s)}</button>`
        )
        .join('');
    synBox.classList.remove('hidden');
  }

  function extractWordAndSentence(wordEl) {
    const rawWord = wordEl.getAttribute('data-word') || wordEl.textContent || '';
    const sentence =
      wordEl.getAttribute('data-sentence') ||
      wordEl.closest('[data-sentence]')?.getAttribute('data-sentence') ||
      '';
    const cleanWord =
      typeof window.normalizeLookupWord === 'function'
        ? window.normalizeLookupWord(rawWord)
        : rawWord.trim();
    return { cleanWord, sentence };
  }

  function initReaderXRay() {
    const readerBox = document.getElementById('reader-text-container');
    const card = document.getElementById('xray-hover-card');
    if (!readerBox || !card || readerBox.dataset.vmXrayBound) return;
    readerBox.dataset.vmXrayBound = '1';

    // Desktop hover with 140ms debounce
    readerBox.addEventListener('mouseover', (e) => {
      if (window.innerWidth < 640) return;
      const wordEl = e.target.closest('.reader-word');
      if (!wordEl) return;
      if (xrayState.closeTimer) {
        clearTimeout(xrayState.closeTimer);
        xrayState.closeTimer = null;
      }
      if (xrayState.open && xrayState.anchorEl === wordEl) return;
      if (xrayState.openTimer) clearTimeout(xrayState.openTimer);
      xrayState.openTimer = setTimeout(() => {
        const { cleanWord, sentence } = extractWordAndSentence(wordEl);
        if (!cleanWord) return;
        xrayState.pinned = false;
        openXRayForElement(wordEl, { pinned: false });
        if (typeof window.lookupWord === 'function') {
          window.lookupWord(cleanWord, sentence, { silent: true });
        }
      }, 140);
    });

    readerBox.addEventListener('mouseout', (e) => {
      const wordEl = e.target.closest('.reader-word');
      if (!wordEl) return;
      if (xrayState.openTimer) {
        clearTimeout(xrayState.openTimer);
        xrayState.openTimer = null;
      }
      const next = e.relatedTarget;
      if (next && card.contains(next)) return;
      scheduleXRayClose();
    });

    // Keyboard focus (:focus-visible) opens immediately (0ms), skipping post-Escape focus restore
    readerBox.addEventListener('focusin', (e) => {
      if (xrayState.suppressNextFocus) {
        xrayState.suppressNextFocus = false;
        return;
      }
      const wordEl = e.target.closest('.reader-word');
      if (!wordEl) return;
      if (typeof wordEl.matches === 'function' && !wordEl.matches(':focus-visible')) return;
      const { cleanWord, sentence } = extractWordAndSentence(wordEl);
      if (!cleanWord) return;
      openXRayForElement(wordEl, { pinned: true });
      if (typeof window.lookupWord === 'function') {
        window.lookupWord(cleanWord, sentence, { silent: true });
      }
    });

    card.addEventListener('mouseenter', () => {
      if (xrayState.closeTimer) {
        clearTimeout(xrayState.closeTimer);
        xrayState.closeTimer = null;
      }
    });

    card.addEventListener('mouseleave', () => {
      scheduleXRayClose();
    });

    card.addEventListener('click', (e) => {
      const speakSyn = e.target.closest('[data-xray-speak]');
      if (speakSyn) {
        speakClientOnly(speakSyn.getAttribute('data-xray-speak'));
        return;
      }
      if (e.target.closest('#xray-close-btn')) {
        closeXRayCard(true);
        return;
      }
      if (e.target.closest('#xray-practice-cloze-btn')) {
        closeXRayCard(false);
        if (typeof window.switchTab === 'function') window.switchTab('fill');
      }
    });

    document.addEventListener('click', (e) => {
      if (!isXRayOpen()) return;
      if (card.contains(e.target) || e.target.closest('.reader-word')) return;
      closeXRayCard(false);
    });

    window.addEventListener('resize', () => {
      if (isXRayOpen() && xrayState.anchorEl) positionXRayCard(xrayState.anchorEl);
    });
    readerBox.addEventListener(
      'scroll',
      () => {
        if (isXRayOpen() && xrayState.anchorEl && window.innerWidth >= 640) {
          positionXRayCard(xrayState.anchorEl);
        }
      },
      { passive: true }
    );
  }

  // =========================================================================
  // Feature 4A: Ghost-Typing Active Recall (Flashcard Front)
  // =========================================================================
  const ghostState = {
    recallMode: true,
    targetWord: '',
    chars: [],       // [{ ch, isTypable, matched }]
    cursor: 0,
    completed: false,
    errorTimer: null,
    flipTimer: null,
  };

  function isTypableChar(ch) {
    return /^[a-zA-Z0-9]$/.test(ch);
  }

  function findNextTypable(chars, fromIdx) {
    let i = fromIdx;
    while (i < chars.length && !chars[i].isTypable) i += 1;
    return i;
  }

  function maskWordInClue(sentence, word) {
    const raw = String(sentence || '').trim();
    if (!raw || !word) return '';
    try {
      const escaped = word.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
      const re = new RegExp(`\\b${escaped}\\w*\\b`, 'gi');
      if (re.test(raw)) return raw.replace(re, '_____');
    } catch (_) {}
    return '';
  }

  function renderGhostSlots() {
    const slotsEl = document.getElementById('fc-ghost-slots');
    if (!slotsEl) return;
    slotsEl.classList.toggle('is-complete', ghostState.completed);
    slotsEl.innerHTML = ghostState.chars
      .map((item, idx) => {
        if (!item.isTypable) {
          const disp = item.ch === ' ' ? '' : safeEscape(item.ch);
          return `<span class="vm-ghost-sep" aria-hidden="true">${disp}</span>`;
        }
        const isCurrent = !ghostState.completed && idx === ghostState.cursor;
        const st = item.matched ? 'matched' : isCurrent ? 'active' : 'empty';
        const disp = item.matched ? safeEscape(item.ch) : '_';
        return `<span class="vm-ghost-slot" data-index="${idx}" data-state="${st}">${disp}</span>`;
      })
      .join('');
  }

  function renderGhostTyping(wordObj) {
    if (ghostState.errorTimer) {
      clearTimeout(ghostState.errorTimer);
      ghostState.errorTimer = null;
    }
    if (ghostState.flipTimer) {
      clearTimeout(ghostState.flipTimer);
      ghostState.flipTimer = null;
    }

    const classicEl = document.getElementById('fc-front-classic');
    const ghostZone = document.getElementById('fc-ghost-typing');
    const meaningEl = document.getElementById('fc-ghost-meaning');
    const clueEl = document.getElementById('fc-ghost-clue');
    const toggleBtn = document.getElementById('btn-fc-recall-mode');

    if (toggleBtn) {
      toggleBtn.classList.toggle('is-active', ghostState.recallMode);
      toggleBtn.setAttribute('aria-pressed', ghostState.recallMode ? 'true' : 'false');
    }

    if (!wordObj || !wordObj.word || !ghostState.recallMode) {
      ghostState.targetWord = '';
      ghostState.chars = [];
      ghostState.cursor = 0;
      ghostState.completed = false;
      if (classicEl) classicEl.classList.remove('hidden');
      if (ghostZone) ghostZone.classList.add('hidden');
      return;
    }

    const decodedWord =
      typeof window.decodeHtmlEntities === 'function'
        ? window.decodeHtmlEntities(wordObj.word)
        : String(wordObj.word || '');
    const meaningText =
      typeof window.cleanVietnamese === 'function'
        ? window.cleanVietnamese(wordObj.meaning_vi || '')
        : String(wordObj.meaning_vi || '');

    ghostState.targetWord = decodedWord.trim();
    ghostState.chars = Array.from(ghostState.targetWord).map((ch) => ({
      ch,
      isTypable: isTypableChar(ch),
      matched: false,
    }));
    ghostState.cursor = findNextTypable(ghostState.chars, 0);
    ghostState.completed = ghostState.cursor >= ghostState.chars.length;

    if (classicEl) classicEl.classList.add('hidden');
    if (ghostZone) ghostZone.classList.remove('hidden');
    if (meaningEl) meaningEl.textContent = meaningText || 'Nhập từ tiếng Anh tương ứng';

    if (clueEl) {
      const masked = maskWordInClue(wordObj.example_sentence, ghostState.targetWord);
      if (masked) {
        clueEl.textContent = `"${masked}"`;
        clueEl.classList.remove('hidden');
      } else {
        clueEl.textContent = '';
        clueEl.classList.add('hidden');
      }
    }

    renderGhostSlots();
  }

  function toggleRecallMode() {
    ghostState.recallMode = !ghostState.recallMode;
    const words = getAppWords();
    const curIdx = typeof state !== 'undefined' ? Number(state.currentCardIndex) || 0 : 0;
    renderGhostTyping(words[curIdx] || null);
  }

  function handleGhostKeydown(e) {
    if (!ghostState.recallMode || !ghostState.targetWord || ghostState.completed) return false;
    if (e.isComposing || e.keyCode === 229) return false;
    if (e.ctrlKey || e.altKey || e.metaKey) return false;
    if (typeof state !== 'undefined' && state.isCardFlipped) return false;

    // Never trap Space: caller handles Space -> flipCurrentCard()
    if (e.code === 'Space' || e.key === ' ') return false;

    if (e.key === 'Backspace') {
      let prev = ghostState.cursor - 1;
      while (prev >= 0 && !ghostState.chars[prev].isTypable) prev -= 1;
      if (prev >= 0) {
        e.preventDefault();
        ghostState.chars[prev].matched = false;
        ghostState.cursor = prev;
        renderGhostSlots();
        return true;
      }
      return false;
    }

    if (typeof e.key !== 'string' || e.key.length !== 1 || !isTypableChar(e.key)) {
      return false;
    }

    const expected = ghostState.chars[ghostState.cursor];
    if (!expected) return false;
    e.preventDefault();

    if (e.key.toLowerCase() === expected.ch.toLowerCase()) {
      expected.matched = true;
      ghostState.cursor = findNextTypable(ghostState.chars, ghostState.cursor + 1);
      if (ghostState.cursor >= ghostState.chars.length) {
        ghostState.completed = true;
        renderGhostSlots();
        ghostState.flipTimer = setTimeout(() => {
          if (typeof state !== 'undefined' && !state.isCardFlipped && typeof window.flipCurrentCard === 'function') {
            window.flipCurrentCard();
          }
        }, 220);
      } else {
        renderGhostSlots();
      }
      return true;
    }

    // Wrong key: trigger micro-shake (or border highlight under prefers-reduced-motion)
    const slotsEl = document.getElementById('fc-ghost-slots');
    if (slotsEl) {
      const slot = slotsEl.querySelector(`[data-index="${ghostState.cursor}"]`);
      if (slot) {
        slot.setAttribute('data-state', 'error');
        slot.classList.remove('is-shake');
        void slot.offsetWidth;
        slot.classList.add('is-shake');
        if (ghostState.errorTimer) clearTimeout(ghostState.errorTimer);
        ghostState.errorTimer = setTimeout(() => {
          slot.classList.remove('is-shake');
          if (!ghostState.completed && ghostState.chars[ghostState.cursor] && !ghostState.chars[ghostState.cursor].matched) {
            slot.setAttribute('data-state', 'active');
          }
        }, 240);
      }
    }
    return true;
  }

  // =========================================================================
  // Feature 4B: Nuance Spectrum Rail (Flashcard Back & Thesaurus)
  // =========================================================================
  function normalizeSpectrumItems(rawList, savedSet) {
    return (rawList || [])
      .map((item) => {
        if (typeof item === 'string') {
          const w = item.trim();
          return w ? { word: w, meaning_vi: '', is_saved: savedSet.has(w.toLowerCase()) } : null;
        }
        if (item && item.word) {
          const w = String(item.word).trim();
          return w
            ? {
                word: w,
                meaning_vi: String(item.meaning_vi || '').trim(),
                pos: String(item.pos || '').trim(),
                is_saved: Boolean(item.is_saved) || savedSet.has(w.toLowerCase()),
              }
            : null;
        }
        return null;
      })
      .filter(Boolean);
  }

  function renderNuanceSpectrum(containerEl, payload) {
    if (!containerEl) return;
    const savedSet = new Set(getAppWords().map((w) => String(w.word || '').toLowerCase()));
    const maxPerSide = payload && payload.compact ? 4 : 6;
    const ants = normalizeSpectrumItems(payload && payload.antonyms, savedSet).slice(0, maxPerSide);
    const syns = normalizeSpectrumItems(payload && payload.synonyms, savedSet).slice(0, maxPerSide);
    const headword = String((payload && payload.headword) || '').trim();

    if (ants.length === 0 && syns.length === 0) {
      containerEl.innerHTML = '';
      containerEl.classList.add('hidden');
      return;
    }

    const renderChip = (it, pole) => {
      const safeW = safeEscape(it.word);
      const safeM = safeEscape(it.meaning_vi || '');
      const poleCls = pole === 'antonym' ? 'vm-nuance-chip--ant' : 'vm-nuance-chip--syn';
      const saveLabel = it.is_saved
        ? `Đã lưu từ ${safeW} trong kho`
        : `Lưu từ ${pole === 'antonym' ? 'trái nghĩa' : 'đồng nghĩa'} ${safeW} vào kho học`;
      return `
        <span class="vm-nuance-chip ${poleCls}">
          <button type="button" class="vm-nuance-word-btn" data-nuance-action="speak" data-word="${safeW}" data-meaning="${safeM}" data-pole="${pole}" aria-label="Nghe phát âm ${safeW}">${safeW}</button>
          <button type="button" class="vm-nuance-save-btn${it.is_saved ? ' is-saved' : ''}" data-nuance-action="save" data-word="${safeW}" data-meaning="${safeM}" aria-label="${saveLabel}" ${it.is_saved ? 'disabled' : ''}>
            <i data-lucide="${it.is_saved ? 'check' : 'plus'}" class="w-3.5 h-3.5"></i>
          </button>
        </span>
      `;
    };

    containerEl.innerHTML = `
      <div class="vm-nuance-rail${payload && payload.compact ? ' is-compact' : ''}" role="group" aria-label="Quang phổ sắc thái từ vựng">
        <div class="vm-nuance-axis" aria-hidden="true">
          <span class="vm-nuance-pole-label vm-nuance-pole--ant">Trái nghĩa</span>
          <span class="vm-nuance-track"></span>
          <span class="vm-nuance-anchor-dot"></span>
          <span class="vm-nuance-track vm-nuance-track--right"></span>
          <span class="vm-nuance-pole-label vm-nuance-pole--syn">Đồng nghĩa học thuật</span>
        </div>
        <div class="vm-nuance-lanes">
          <div class="vm-nuance-lane vm-nuance-lane--ant">
            ${ants.length > 0 ? ants.map((it) => renderChip(it, 'antonym')).join('') : '<span class="vertx-muted text-xs italic">Không có từ trái nghĩa</span>'}
          </div>
          <div class="vm-nuance-center">
            <span class="vm-nuance-headword">${safeEscape(headword || 'Từ gốc')}</span>
          </div>
          <div class="vm-nuance-lane vm-nuance-lane--syn">
            ${syns.length > 0 ? syns.map((it) => renderChip(it, 'synonym')).join('') : '<span class="vertx-muted text-xs italic">Chưa có từ đồng nghĩa</span>'}
          </div>
        </div>
        <div class="vm-nuance-preview hidden" aria-live="polite"></div>
      </div>
    `;
    containerEl.classList.remove('hidden');
    if (typeof window.refreshIcons === 'function') {
      window.refreshIcons(containerEl);
    }
  }

  async function saveNuanceWord(word, meaning, btnEl) {
    if (!word || (btnEl && btnEl.disabled)) return;
    if (btnEl) btnEl.disabled = true;
    const fetcher = typeof window.authFetch === 'function' ? window.authFetch : window.fetch;
    try {
      const res = await fetcher('/api/words/manual', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          word,
          meaning_vi: meaning || `Liên kết sắc thái (${word})`,
          ipa: `/${word}/`,
          pos: 'word',
          example_sentence: '',
          cefr_level: 'B2',
        }),
      });
      if (res.ok) {
        if (btnEl) {
          btnEl.classList.add('is-saved');
          btnEl.innerHTML = '<i data-lucide="check" class="w-3.5 h-3.5"></i>';
          btnEl.setAttribute('aria-label', `Đã lưu từ ${word} trong kho`);
          if (typeof window.refreshIcons === 'function') window.refreshIcons(btnEl);
        }
        if (typeof window.loadWords === 'function') await window.loadWords();
        if (typeof window.loadStats === 'function') await window.loadStats();
        if (typeof window.showToast === 'function') {
          window.showToast(`Đã lưu nhanh "${word}" vào kho từ vựng!`);
        }
      } else if (btnEl) {
        btnEl.disabled = false;
      }
    } catch (_) {
      if (btnEl) btnEl.disabled = false;
    }
  }

  function handleNuanceClicks(e) {
    const toggleBtn = e.target.closest('#btn-fc-recall-mode');
    if (toggleBtn) {
      e.stopPropagation();
      toggleRecallMode();
      return;
    }

    const actionBtn = e.target.closest('[data-nuance-action]');
    if (!actionBtn) return;
    e.stopPropagation();
    const action = actionBtn.getAttribute('data-nuance-action');
    const word = actionBtn.getAttribute('data-word') || '';
    const meaning = actionBtn.getAttribute('data-meaning') || '';
    const pole = actionBtn.getAttribute('data-pole') || 'synonym';

    if (action === 'speak') {
      speakClientOnly(word);
      const rail = actionBtn.closest('.vm-nuance-rail');
      const preview = rail ? rail.querySelector('.vm-nuance-preview') : null;
      if (preview && word) {
        const tag = pole === 'antonym' ? 'Trái nghĩa' : 'Đồng nghĩa';
        preview.innerHTML = `<strong>${safeEscape(word)}</strong> <span class="vertx-muted">(${tag})</span>${meaning ? `: ${safeEscape(meaning)}` : ''}`;
        preview.classList.remove('hidden');
      }
      return;
    }

    if (action === 'save') {
      saveNuanceWord(word, meaning, actionBtn);
    }
  }

  function initMicroSprints() {
    if (!document.body.dataset.vmSprintBound) {
      document.body.dataset.vmSprintBound = '1';
      document.addEventListener('click', handleSprintClick);
      document.addEventListener('click', handleBentoClicks);
      document.addEventListener('click', handleNuanceClicks);
      document.addEventListener('keydown', handleBentoDrawerKeydown, true);
    }
    if (document.getElementById('auth-micro-sprint')) {
      createSprintInstance('auth-micro-sprint', 'auth');
    }
    if (document.getElementById('welcome-micro-sprint')) {
      createSprintInstance('welcome-micro-sprint', 'welcome');
    }
    const confirmBtn = document.getElementById('sprint-sync-confirm-btn');
    if (confirmBtn && !confirmBtn.dataset.bound) {
      confirmBtn.dataset.bound = '1';
      confirmBtn.addEventListener('click', syncPendingSprintWords);
    }
    const dismissBtn = document.getElementById('sprint-sync-dismiss-btn');
    if (dismissBtn && !dismissBtn.dataset.bound) {
      dismissBtn.dataset.bound = '1';
      dismissBtn.addEventListener('click', dismissPendingSprintSync);
    }
    renderMemoryDecayBento();
    initReaderXRay();
  }

  // Expose public API
  window.VocabInnovations = {
    SPRINT_DECKS,
    initMicroSprints,
    setAuthGateLoading,
    checkPendingSprintSync,
    syncPendingSprintWords,
    dismissPendingSprintSync,
    computeRetrievability,
    getDecayCandidates,
    renderMemoryDecayBento,
    recordReviewActivity,
    startRescueSession,
    consumeActiveRescueQueue,
    onSrsCardReviewed,
    exitRescueSession,
    setBentoDrawerOpen,
    syncTabHudVisibility,
    initReaderXRay,
    openXRayForElement,
    closeXRayCard,
    isXRayOpen,
    updateXRaySynonyms,
    renderGhostTyping,
    toggleRecallMode,
    handleGhostKeydown,
    renderNuanceSpectrum,
  };

  if (document.readyState === 'loading') {
    document.addEventListener('DOMContentLoaded', initMicroSprints);
  } else {
    initMicroSprints();
  }
})();
