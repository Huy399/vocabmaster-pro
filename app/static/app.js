/**
 * VocabMaster Frontend Application Logic
 * Supports 6 Learning Modes, Audio Speech Synthesis, and SRS SM-2 Tracking.
 */

const BG_PRESETS = {
  workspace: 'https://images.unsplash.com/photo-1499750310107-5fef28a66643?q=80&w=1600&auto=format&fit=crop',
  nature: 'https://images.unsplash.com/photo-1464822759023-fed622ff2c3b?q=80&w=1600&auto=format&fit=crop',
  night: 'https://images.unsplash.com/photo-1506703719100-a0f3a48c0f86?q=80&w=1600&auto=format&fit=crop',
  sunset: 'https://images.unsplash.com/photo-1507525428034-b723cf961d3e?q=80&w=1600&auto=format&fit=crop'
};

// Multi-Provider AI Configuration (synced with backend /api/ai/providers contract)
const AI_PROVIDERS_CONFIG = {
  gemini: {
    label: 'Google Gemini',
    defaultModel: 'gemini-3.8-flash',
    models: ['gemini-3.8-flash', 'gemini-3.6-flash', 'gemini-3.5-flash', 'gemini-3.5-flash-lite', 'gemini-4-hydrogen', 'gemini-4-neon', 'gemini-4-argon', 'gemini-4-carbon'],
    docsUrl: 'https://aistudio.google.com/apikey',
    placeholder: 'AIzaSy...',
    requiresKey: true
  },
  openai: {
    label: 'OpenAI',
    defaultModel: 'gpt-6-luna',
    models: ['gpt-6-luna', 'gpt-6.1-terra', 'gpt-6.2-sol', 'gpt-6.2-astra'],
    docsUrl: 'https://platform.openai.com/api-keys',
    placeholder: 'sk-...',
    requiresKey: true
  },
  groq: {
    label: 'Groq',
    defaultModel: 'openai/gpt-oss-20b',
    models: ['openai/gpt-oss-20b', 'openai/gpt-oss-120b', 'qwen/qwen3.8-27b', 'qwen/qwen3-32b'],
    docsUrl: 'https://console.groq.com/keys',
    placeholder: 'gsk_...',
    requiresKey: true
  },
  openrouter: {
    label: 'OpenRouter',
    defaultModel: 'openrouter/free',
    models: ['openrouter/free', 'google/gemini-3.8-flash', 'openai/gpt-6.2-sol', 'deepseek/deepseek-flash'],
    docsUrl: 'https://openrouter.ai/keys',
    placeholder: 'sk-or-...',
    requiresKey: true
  },
  deepseek: {
    label: 'DeepSeek',
    defaultModel: 'deepseek-flash',
    models: ['deepseek-flash', 'deepseek-v4-pro'],
    docsUrl: 'https://platform.deepseek.com/api_keys',
    placeholder: 'sk-...',
    requiresKey: true
  },
  custom: {
    label: 'Custom / Local',
    defaultModel: 'llama3.2',
    models: [],
    docsUrl: '',
    placeholder: 'Tùy chọn (để trống nếu dùng Ollama local)',
    requiresKey: false
  }
};

const LEGACY_MODEL_MIGRATIONS = {
  gemini: {
    'gemini-1.5-flash': 'gemini-3.8-flash',
    'gemini-1.5-pro': 'gemini-4-argon',
    'gemini-2.0-flash': 'gemini-3.8-flash',
    'gemini-2.0-flash-lite': 'gemini-3.5-flash-lite',
    'gemini-2.5-flash': 'gemini-3.8-flash',
    'gemini-2.5-flash-lite': 'gemini-3.5-flash-lite',
    'gemini-2.5-pro': 'gemini-4-argon'
  },
  openai: {
    'gpt-4o-mini': 'gpt-6-luna',
    'gpt-4.1-nano': 'gpt-6-luna',
    'gpt-4.1-mini': 'gpt-6.1-terra',
    'gpt-4o': 'gpt-6.2-sol'
  },
  groq: {
    'llama-3.3-70b-versatile': 'openai/gpt-oss-20b',
    'llama-3.1-8b-instant': 'openai/gpt-oss-20b'
  },
  openrouter: {
    'google/gemini-2.5-flash': 'google/gemini-3.8-flash',
    'openai/gpt-4o-mini': 'openai/gpt-6.2-sol',
    'meta-llama/llama-3.3-70b-instruct:free': 'openrouter/free'
  },
  deepseek: {
    'deepseek-chat': 'deepseek-flash',
    'deepseek-reasoner': 'deepseek-v4-pro'
  }
};

function normalizeAiProvider(rawProvider) {
  const p = String(rawProvider || '').trim().toLowerCase();
  return Object.prototype.hasOwnProperty.call(AI_PROVIDERS_CONFIG, p) ? p : 'gemini';
}

function sanitizeClientApiKey(raw) {
  if (raw == null) return '';
  let s = String(raw)
    .replace(/[\u200B-\u200D\uFEFF]/g, '')
    .replace(/[\r\n]+/g, '')
    .trim();
  // Strip surrounding quotes first, then optional Bearer prefix, then quotes/whitespace again
  s = s.replace(/^['"]+|['"]+$/g, '').trim();
  s = s.replace(/^bearer\s+/i, '').trim();
  s = s.replace(/^['"]+|['"]+$/g, '').trim();
  return s;
}

function isValidHeaderAscii(str) {
  if (typeof str !== 'string') return false;
  return /^[\x20-\x7E]*$/.test(str);
}

function normalizeClientModel(provider, rawModel) {
  const normProvider = normalizeAiProvider(provider);
  const cfg = AI_PROVIDERS_CONFIG[normProvider];
  const m = String(rawModel || '').trim();
  if (!m) return cfg.defaultModel;
  const providerMigrations = LEGACY_MODEL_MIGRATIONS[normProvider];
  if (providerMigrations && providerMigrations[m]) {
    return providerMigrations[m];
  }
  const ml = m.toLowerCase();
  if (normProvider === 'gemini') {
    if (providerMigrations && providerMigrations[ml]) {
      return providerMigrations[ml];
    }
    if (/^gemini-(?:1\.[05]|2\.[05])/i.test(ml)) {
      if (ml.includes('lite')) return 'gemini-3.5-flash-lite';
      if (ml.includes('pro')) return 'gemini-4-argon';
      return cfg.defaultModel;
    }
  }
  return m;
}

// Authenticated fetch bridge & per-user localStorage isolation helpers
function authFetch(url, options) {
  return window.VocabAuth.authFetch(url, options);
}

function getUserStorageKey(baseKey) {
  const user = window.VocabAuth && typeof window.VocabAuth.getCurrentUser === 'function'
    ? window.VocabAuth.getCurrentUser()
    : null;
  if (user && user.uid) {
    return `vm_u_${user.uid}_${baseKey}`;
  }
  return baseKey;
}

function userStorageGet(baseKey) {
  try {
    return localStorage.getItem(getUserStorageKey(baseKey));
  } catch (_) {
    return null;
  }
}

function userStorageSet(baseKey, value) {
  try {
    localStorage.setItem(getUserStorageKey(baseKey), String(value));
  } catch (_) {}
}

function userStorageRemove(baseKey) {
  try {
    localStorage.removeItem(getUserStorageKey(baseKey));
  } catch (_) {}
}

function loadStoredLiveModels() {
  const cleaned = {};
  try {
    const raw = userStorageGet('vocab_ai_live_models');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        Object.keys(AI_PROVIDERS_CONFIG).forEach((pid) => {
          if (Array.isArray(parsed[pid])) {
            cleaned[pid] = parsed[pid]
              .map(m => String(m || '').trim())
              .filter(Boolean)
              .slice(0, 80);
          }
        });
      }
    }
  } catch (_) {}
  return cleaned;
}

function loadStoredAiKeys() {
  const cleaned = {};
  try {
    const raw = userStorageGet('vocab_ai_keys');
    if (raw) {
      const parsed = JSON.parse(raw);
      if (parsed && typeof parsed === 'object' && !Array.isArray(parsed)) {
        Object.keys(AI_PROVIDERS_CONFIG).forEach((pid) => {
          const val = sanitizeClientApiKey(parsed[pid] || '');
          if (val && isValidHeaderAscii(val)) {
            cleaned[pid] = val;
          }
        });
      }
    }
  } catch (_) {}
  const authRequired = window.VocabAuth && typeof window.VocabAuth.isAuthRequired === 'function'
    ? window.VocabAuth.isAuthRequired()
    : false;
  if (!authRequired) {
    const rawLegacyKey = localStorage.getItem('vocab_gemini_key');
    const legacyKey = sanitizeClientApiKey(rawLegacyKey || '');
    if (legacyKey && isValidHeaderAscii(legacyKey) && !cleaned.gemini) {
      cleaned.gemini = legacyKey;
      userStorageSet('vocab_ai_keys', JSON.stringify(cleaned));
    }
    if (rawLegacyKey !== null) {
      try {
        localStorage.removeItem('vocab_gemini_key');
      } catch (_) {}
    }
  }
  return cleaned;
}

// Defer user-scoped localStorage reads until VocabAuth resolves active uid
const initialAiProvider = 'gemini';
const initialAiKeys = {};
const initialAiModel = AI_PROVIDERS_CONFIG.gemini.defaultModel;

// Application State
const state = {
  words: [],
  dueWords: [],
  currentCardIndex: 0,
  isCardFlipped: false,
  
  // SRS Session State
  srsIndex: 0,
  isSrsRevealed: false,

  // Quiz State
  quizQuestions: [],
  quizIndex: 0,
  quizScore: 0,
  quizStreak: 0,
  currentQuizWord: null,

  // Fill in the Blank State
  fillQuestions: [],
  fillIndex: 0,
  fillScore: 0,
  currentFillWord: null,

  // Matching Game State
  matchCards: [],
  selectedMatchCards: [],
  matchedPairsCount: 0,
  matchTimerInterval: null,
  matchSeconds: 0,

  // Reader State
  currentDoc: null,
  activeLookupWord: null,

  // Thesaurus State
  thesaurusData: null,

  // Multi-provider AI & Legacy Gemini Settings (hydrated per-user after VocabAuth.init)
  aiProvider: initialAiProvider,
  aiModel: initialAiModel,
  aiBaseUrl: '',
  aiKeys: initialAiKeys,
  aiLiveModels: {},
  geminiApiKey: '',
  geminiModel: AI_PROVIDERS_CONFIG.gemini.defaultModel,
  ttsVoice: 'en-US',
  themeMode: localStorage.getItem('vocabmaster_theme_mode') || 'system',
  themeColor: localStorage.getItem('vocabmaster_theme_color') || 'indigo',

  // Background Settings (hydrated per-user after VocabAuth.init)
  bgUrl: '',
  bgOverlay: 35,
  bgBlur: 0,
  bgPreset: 'none',
  bgBlobUrl: null,
  bgLoadedUrl: '',
  _bgFetchCtrl: null,
  _bgLoadSeq: 0,
  _sessionBootstrapped: false,

  // Submission & Timeout Safety Locks
  isCardSubmitting: false,
  srsReviewedCount: 0,
  matchTimeouts: []
};

function syncLegacyGeminiStorage() {
  state.geminiApiKey = sanitizeClientApiKey(state.aiKeys.gemini || '');
  state.geminiModel = state.aiProvider === 'gemini'
    ? normalizeClientModel('gemini', state.aiModel)
    : normalizeClientModel('gemini', userStorageGet('vocab_gemini_model') || state.geminiModel || AI_PROVIDERS_CONFIG.gemini.defaultModel);
  try {
    localStorage.removeItem('vocab_gemini_key');
  } catch (_) {}
  userStorageSet('vocab_gemini_model', state.geminiModel);
}

// Legacy model migration runs inside reloadUserPreferencesAndBootstrap() after auth resolves

function getActiveAiKey(providerOverride) {
  const provider = normalizeAiProvider(providerOverride || state.aiProvider);
  const raw = (state.aiKeys && state.aiKeys[provider]) || (provider === 'gemini' ? state.geminiApiKey : '');
  return sanitizeClientApiKey(raw);
}

function isAiConfigured(overrides = {}) {
  const provider = normalizeAiProvider(overrides.provider || state.aiProvider);
  const baseUrl = String(overrides.baseUrl !== undefined ? overrides.baseUrl : state.aiBaseUrl || '').trim();
  const key = overrides.key !== undefined ? sanitizeClientApiKey(overrides.key) : getActiveAiKey(provider);
  if (provider === 'custom') {
    return /^https?:\/\/.+/i.test(baseUrl) && isValidHeaderAscii(baseUrl);
  }
  return Boolean(key && isValidHeaderAscii(key));
}

function buildAiHeaders(overrides = {}) {
  const provider = normalizeAiProvider(overrides.provider || state.aiProvider);
  const cfg = AI_PROVIDERS_CONFIG[provider];
  const model = normalizeClientModel(provider, overrides.model !== undefined ? overrides.model : state.aiModel || cfg.defaultModel);
  const baseUrl = String(overrides.baseUrl !== undefined ? overrides.baseUrl : state.aiBaseUrl || '').trim();
  const rawKey = overrides.key !== undefined ? overrides.key : getActiveAiKey(provider);
  const key = sanitizeClientApiKey(rawKey);

  const headers = {
    'X-AI-Provider': provider
  };
  if (model && isValidHeaderAscii(model)) {
    headers['X-AI-Model'] = model;
  }
  if (key && isValidHeaderAscii(key)) {
    headers['X-AI-API-Key'] = key;
  }
  if (provider === 'custom' && baseUrl && isValidHeaderAscii(baseUrl)) {
    headers['X-AI-Base-Url'] = baseUrl;
  }
  return headers;
}

syncLegacyGeminiStorage();

// BỘ TĂNG TỐC: Cache kết quả thesaurus phía client — tra lại từ đã tra sẽ tức thời
const thesaurusCache = new Map();
const THESAURUS_CACHE_MAX = 200;
const translateCache = new Map();
const TRANSLATE_CACHE_MAX = 1000;

function escapeRegex(str) {
  if (!str) return '';
  return String(str).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
}

/**
 * Giải mã an toàn các HTML entities phổ biến (&amp;, &lt;, &gt;, &quot;, &#x27;, &#39;, &apos;)
 * CHỈ dùng trước khi truyền qua escapeHtml() hoặc gán .textContent — không bao giờ gán trực tiếp vào innerHTML.
 */
function decodeHtmlEntities(str) {
  if (!str) return '';
  return String(str).replace(/&(?:amp|lt|gt|quot|apos|nbsp|#x27|#39);/gi, (entity) => {
    switch (entity.toLowerCase()) {
      case '&amp;': return '&';
      case '&lt;': return '<';
      case '&gt;': return '>';
      case '&quot;': return '"';
      case '&apos;':
      case '&#x27;':
      case '&#39;': return "'";
      case '&nbsp;': return ' ';
      default: return entity;
    }
  });
}

function escapeHtml(str) {
  if (!str) return '';
  return String(str)
    .replace(/&/g, '&amp;')
    .replace(/</g, '&lt;')
    .replace(/>/g, '&gt;')
    .replace(/"/g, '&quot;')
    .replace(/'/g, '&#39;');
}

/**
 * Mã hóa an toàn 100% để truyền chuỗi động vào inline JavaScript string literal
 * Hoàn toàn miễn nhiễm với dấu nháy đơn, nháy kép, dấu ngoặc, ký tự xuống dòng và XSS
 */
function encodeJsArg(str) {
  return encodeURIComponent(String(str ?? '')).replace(/[!'()*]/g, c => '%' + c.charCodeAt(0).toString(16).toUpperCase());
}

/**
 * Chuẩn hóa từ tra cứu khi click trong bài đọc hoặc nhập liệu
 * Loại bỏ dấu câu (dấu phẩy, chấm, ngoặc, nháy kép, chấm phẩy...) ở đầu và cuối từ
 * Giữ nguyên dấu gạch nối hoặc nháy đơn bên trong từ (ví dụ: well-known, don't, state-of-the-art)
 */
function normalizeLookupWord(str) {
  if (!str) return '';
  let w = String(str).trim();
  // Loại bỏ các ký tự không phải chữ cái và số ở đầu và cuối từ
  w = w.replace(/^[^\p{L}\p{N}]+|[^\p{L}\p{N}]+$/gu, '');
  // Chuẩn hóa dấu nháy đơn unicode (’ -> ') và gạch nối unicode (– -> -)
  w = w.replace(/[\u2018\u2019\u02bc\u0060\u00b4]/g, "'");
  w = w.replace(/[\u2013\u2014\u2010\u2011\u2012\u2015]/g, "-");
  return w.trim();
}

/**
 * Sinh danh sách các biến thể gốc từ (lemmatization candidates)
 * Phục vụ cơ chế Fallback Zero-Fail khi tra từ số nhiều, chia thì, trạng từ, danh từ hóa...
 */
function getEnglishLemmaCandidates(word) {
  if (!word) return [];
  const w = word.toLowerCase();
  const cands = [];

  // Bỏ 's sở hữu cách
  if (w.endsWith("'s")) cands.push(w.slice(0, -2));
  // -ies -> -y (technologies -> technology, countries -> country)
  if (w.endsWith("ies") && w.length > 4) cands.push(w.slice(0, -3) + "y");
  // -ves -> -f / -fe (wolves -> wolf, knives -> knife)
  if (w.endsWith("ves") && w.length > 4) {
    cands.push(w.slice(0, -3) + "f");
    cands.push(w.slice(0, -3) + "fe");
  }
  // -es (watches -> watch, boxes -> box, changes -> change)
  if (w.endsWith("es") && w.length > 3) {
    cands.push(w.slice(0, -2));
    cands.push(w.slice(0, -1));
  }
  // -s số nhiều
  if (w.endsWith("s") && w.length > 3 && !w.endsWith("ss")) cands.push(w.slice(0, -1));
  // -ily -> -y (heavily -> heavy, happily -> happy)
  if (w.endsWith("ily") && w.length > 4) cands.push(w.slice(0, -3) + "y");
  // -ly trạng từ (meticulously -> meticulous, quickly -> quick)
  if (w.endsWith("ly") && w.length > 3) cands.push(w.slice(0, -2));
  // -ing (running -> run, studying -> study, creating -> create)
  if (w.endsWith("ing") && w.length > 4) {
    cands.push(w.slice(0, -3));
    cands.push(w.slice(0, -3) + "e");
    if (w.length > 5 && w[w.length - 4] === w[w.length - 5]) {
      cands.push(w.slice(0, -4));
    }
  }
  // -ed quá khứ (improved -> improve, created -> create, stopped -> stop)
  if (w.endsWith("ed") && w.length > 3) {
    cands.push(w.slice(0, -2));
    cands.push(w.slice(0, -1));
    if (w.length > 5 && w[w.length - 3] === w[w.length - 4]) {
      cands.push(w.slice(0, -3));
    }
  }
  // -ness danh từ hóa (happiness -> happy, kindness -> kind)
  if (w.endsWith("happiness")) cands.push("happy");
  else if (w.endsWith("iness") && w.length > 5) cands.push(w.slice(0, -5) + "y");
  else if (w.endsWith("ness") && w.length > 5) cands.push(w.slice(0, -4));
  // -ation / -tion
  if (w.endsWith("ation") && w.length > 5) {
    cands.push(w.slice(0, -5));
    cands.push(w.slice(0, -5) + "e");
  }
  // -ment (advancement -> advance, development -> develop)
  if (w.endsWith("ment") && w.length > 5) {
    cands.push(w.slice(0, -4));
  }
  // -est / -er so sánh hơn/nhất
  if (w.endsWith("est") && w.length > 4) cands.push(w.slice(0, -3));
  if (w.endsWith("er") && w.length > 3) cands.push(w.slice(0, -2));

  // Động từ & danh từ bất quy tắc phổ biến
  const irregulars = {
    'children': 'child', 'men': 'man', 'women': 'woman', 'people': 'person',
    'mice': 'mouse', 'feet': 'foot', 'teeth': 'tooth', 'geese': 'goose',
    'went': 'go', 'gone': 'go', 'came': 'come', 'ran': 'run', 'saw': 'see', 'seen': 'see',
    'bought': 'buy', 'thought': 'think', 'taught': 'teach', 'caught': 'catch',
    'felt': 'feel', 'left': 'leave', 'took': 'take', 'taken': 'take'
  };
  if (irregulars[w]) cands.push(irregulars[w]);

  return Array.from(new Set(cands.filter(c => c && c.length >= 2)));
}

let _lastModalTriggerEl = null;
const MODAL_IDS = ['modal-upload', 'modal-settings', 'modal-add-word', 'premade-modal', 'modal-import-report'];
const FOCUSABLE_MODAL_SELECTOR = 'a[href], button:not([disabled]), input:not([disabled]):not([type="hidden"]), select:not([disabled]), textarea:not([disabled]), summary, [tabindex]:not([tabindex="-1"])';

function refreshIcons(root) {
  try {
    if (window.lucide && typeof window.lucide.createIcons === 'function') {
      window.lucide.createIcons({ root: root || document });
    }
  } catch (_) {}
}

function fisherYatesShuffle(arr) {
  const copy = Array.isArray(arr) ? arr.slice() : [];
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = copy[i];
    copy[i] = copy[j];
    copy[j] = tmp;
  }
  return copy;
}

function getActiveOpenModal() {
  for (let i = MODAL_IDS.length - 1; i >= 0; i--) {
    const el = document.getElementById(MODAL_IDS[i]);
    if (el && !el.classList.contains('hidden')) return el;
  }
  return null;
}

function setBackgroundLandmarksInert(isInert) {
  document.querySelectorAll('body > #vertx-app-shell, body > header, body > aside, body > main').forEach((el) => {
    if (isInert) {
      el.setAttribute('inert', '');
      el.setAttribute('aria-hidden', 'true');
    } else {
      el.removeAttribute('inert');
      el.removeAttribute('aria-hidden');
    }
  });
}

function syncModalInertState() {
  const activeModal = getActiveOpenModal();
  setBackgroundLandmarksInert(Boolean(activeModal));
}

function getVisibleModalFocusables(modalEl) {
  if (!modalEl) return [];
  return Array.from(modalEl.querySelectorAll(FOCUSABLE_MODAL_SELECTOR)).filter((el) => {
    if (el.closest('.hidden') || el.hasAttribute('inert')) return false;
    const style = window.getComputedStyle(el);
    return style.display !== 'none' && style.visibility !== 'hidden';
  });
}

function handleModalFocusTrapKeydown(e) {
  if (e.key !== 'Tab') return;
  const activeModal = getActiveOpenModal();
  if (!activeModal) return;
  const focusables = getVisibleModalFocusables(activeModal);
  if (focusables.length === 0) {
    e.preventDefault();
    return;
  }
  const first = focusables[0];
  const last = focusables[focusables.length - 1];
  const current = document.activeElement;
  if (e.shiftKey) {
    if (!activeModal.contains(current) || current === first) {
      e.preventDefault();
      last.focus();
    }
  } else {
    if (!activeModal.contains(current) || current === last) {
      e.preventDefault();
      first.focus();
    }
  }
}

function captureModalFocusTrigger() {
  if (document.activeElement && document.activeElement !== document.body && !getActiveOpenModal()) {
    _lastModalTriggerEl = document.activeElement;
  }
}

function focusModalSafely(modalEl) {
  if (!modalEl) return;
  syncModalInertState();
  const focusables = getVisibleModalFocusables(modalEl);
  const focusTarget = focusables[0] || modalEl;
  if (focusTarget && typeof focusTarget.focus === 'function') {
    window.requestAnimationFrame(() => focusTarget.focus());
  }
}

function restoreModalFocusTrigger() {
  syncModalInertState();
  if (!getActiveOpenModal() && _lastModalTriggerEl && _lastModalTriggerEl.isConnected && typeof _lastModalTriggerEl.focus === 'function') {
    const el = _lastModalTriggerEl;
    _lastModalTriggerEl = null;
    window.requestAnimationFrame(() => el.focus());
  }
}

function closeAllModals() {
  const upload = document.getElementById('modal-upload');
  if (upload && !upload.classList.contains('hidden')) closeUploadModal();

  const settings = document.getElementById('modal-settings');
  if (settings && !settings.classList.contains('hidden')) closeSettingsModal();

  const addWord = document.getElementById('modal-add-word');
  if (addWord && !addWord.classList.contains('hidden')) closeAddWordModal();

  const premade = document.getElementById('premade-modal');
  if (premade && !premade.classList.contains('hidden')) closePremadeModal();

  const importReport = document.getElementById('modal-import-report');
  if (importReport && !importReport.classList.contains('hidden')) closeImportReportModal();
}

// Per-flow AbortController + monotonic request-ID registry
const asyncFlows = {
  loadWords: { ctrl: null, seq: 0 },
  trapQuiz: { ctrl: null, seq: 0 },
  topicSearch: { ctrl: null, seq: 0 },
  lookupWord: { ctrl: null, seq: 0 },
  smartTranslation: { ctrl: null, seq: 0 },
};

function beginAsyncFlow(name) {
  const flow = asyncFlows[name];
  if (!flow) return { signal: undefined, seq: 0 };
  if (flow.ctrl) {
    try { flow.ctrl.abort(); } catch (_) {}
  }
  const ctrl = new AbortController();
  flow.ctrl = ctrl;
  flow.seq += 1;
  return { signal: ctrl.signal, seq: flow.seq, ctrl };
}

function isFlowCurrent(name, seq) {
  const flow = asyncFlows[name];
  return Boolean(flow && flow.seq === seq);
}

function abortAsyncFlow(name) {
  const flow = asyncFlows[name];
  if (!flow) return;
  if (flow.ctrl) {
    try { flow.ctrl.abort(); } catch (_) {}
    flow.ctrl = null;
  }
  flow.seq += 1;
}

function revokeBackgroundBlobUrl() {
  if (state._bgFetchCtrl) {
    try { state._bgFetchCtrl.abort(); } catch (_) {}
    state._bgFetchCtrl = null;
  }
  if (state.bgBlobUrl) {
    try { URL.revokeObjectURL(state.bgBlobUrl); } catch (_) {}
    state.bgBlobUrl = null;
  }
  state.bgLoadedUrl = '';
}

function resetUserSessionState() {
  Object.keys(asyncFlows).forEach((flowName) => abortAsyncFlow(flowName));
  if (typeof ttsManager !== 'undefined' && ttsManager.stopAll) {
    ttsManager.stopAll();
  }
  if (state.matchTimerInterval) {
    clearInterval(state.matchTimerInterval);
    state.matchTimerInterval = null;
  }
  if (Array.isArray(state.matchTimeouts)) {
    state.matchTimeouts.forEach((tid) => clearTimeout(tid));
    state.matchTimeouts = [];
  }
  revokeBackgroundBlobUrl();
  state._bgLoadSeq = (state._bgLoadSeq || 0) + 1;
  state._sessionBootstrapped = false;

  state.words = [];
  state.dueWords = [];
  state.currentCardIndex = 0;
  state.isCardFlipped = false;
  state.srsIndex = 0;
  state.isSrsRevealed = false;
  state.quizQuestions = [];
  state.quizIndex = 0;
  state.quizScore = 0;
  state.quizStreak = 0;
  state.currentQuizWord = null;
  state.fillQuestions = [];
  state.fillIndex = 0;
  state.fillScore = 0;
  state.currentFillWord = null;
  state.matchCards = [];
  state.selectedMatchCards = [];
  state.matchedPairsCount = 0;
  state.matchSeconds = 0;
  state.currentDoc = null;
  state.activeLookupWord = null;
  state.thesaurusData = null;
  state.examDeckTree = null;
  state.examFilter = { deck: '', section: '', group: '', crossOnly: false };
  state.isCardSubmitting = false;
  state.srsReviewedCount = 0;
  state.bgUrl = '';
  state.bgPreset = 'none';
  state.aiProvider = 'gemini';
  state.aiModel = AI_PROVIDERS_CONFIG.gemini.defaultModel;
  state.aiBaseUrl = '';
  state.aiKeys = {};
  state.aiLiveModels = {};
  state.geminiApiKey = '';
  state.geminiModel = AI_PROVIDERS_CONFIG.gemini.defaultModel;

  if (typeof thesaurusCache !== 'undefined' && thesaurusCache.clear) thesaurusCache.clear();
  if (typeof translateCache !== 'undefined' && translateCache.clear) translateCache.clear();
  if (typeof topicSearchState !== 'undefined') {
    topicSearchState.items = [];
    if (topicSearchState.selected) topicSearchState.selected.clear();
    topicSearchState.isLoading = false;
  }
  if (typeof translatorState !== 'undefined') {
    translatorState.extractedWords = [];
    translatorState.lastText = '';
  }

  ['stat-total', 'stat-due', 'stat-learning', 'stat-mastered', 'nav-badge-srs', 'nav-badge-total'].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.textContent = '0';
  });
  syncNavBadgeMirrors();
  const dueBar = document.getElementById('kpi-due-progress');
  if (dueBar) dueBar.style.width = '0%';
  ['vocab-table-body', 'reader-content', 'exam-filter-decks', 'exam-filter-quick'].forEach((id) => {
    const node = document.getElementById(id);
    if (node) node.innerHTML = '';
  });
  const docSelect = document.getElementById('reader-doc-select');
  if (docSelect) docSelect.innerHTML = '';
  const keyInput = document.getElementById('settings-gemini-key');
  if (keyInput) keyInput.value = '';
  const baseUrlInput = document.getElementById('settings-ai-base-url');
  if (baseUrlInput) baseUrlInput.value = '';

  if (typeof closeAllModals === 'function') closeAllModals();
  if (typeof applyBackgroundDOM === 'function') applyBackgroundDOM();
}

function reloadUserPreferencesAndBootstrap() {
  state._sessionBootstrapped = true;
  const provider = normalizeAiProvider(userStorageGet('vocab_ai_provider') || 'gemini');
  const keys = loadStoredAiKeys();
  const rawSavedModel = (userStorageGet('vocab_ai_model') || '').trim();
  const model = normalizeClientModel(
    provider,
    rawSavedModel || (provider === 'gemini' ? userStorageGet('vocab_gemini_model') : '')
  );
  if (rawSavedModel && rawSavedModel !== model) {
    userStorageSet('vocab_ai_model', model);
  }
  state.aiProvider = provider;
  state.aiKeys = keys;
  state.aiModel = model;
  state.aiBaseUrl = (userStorageGet('vocab_ai_base_url') || '').trim();
  state.aiLiveModels = loadStoredLiveModels();
  state.geminiApiKey = keys.gemini || '';
  state.geminiModel = provider === 'gemini'
    ? model
    : normalizeClientModel('gemini', userStorageGet('vocab_gemini_model') || AI_PROVIDERS_CONFIG.gemini.defaultModel);
  state.ttsVoice = userStorageGet('vocab_tts_voice') || 'en-US';
  state.examFilter = loadStoredExamFilter();

  initBackground();
  syncAiSettingsUI();
  updateAiStatusBadges();
  const voiceInput = document.getElementById('settings-tts-voice');
  if (voiceInput) voiceInput.value = state.ttsVoice;

  loadStats();
  loadExamDeckTree().finally(() => {
    loadWords();
  });
  loadDocuments();
}

// ==========================================
// Initialization & Global Event Listeners
// ==========================================
document.addEventListener('DOMContentLoaded', () => {
  initTheme();
  initPerfMode();
  initUploadDropZone();

  ['modal-upload', 'modal-settings', 'modal-add-word', 'premade-modal', 'modal-import-report'].forEach(modalId => {
    const modal = document.getElementById(modalId);
    if (modal) {
      modal.addEventListener('click', (e) => {
        if (e.target === modal) {
          if (modalId === 'modal-upload') closeUploadModal();
          else if (modalId === 'modal-settings') closeSettingsModal();
          else if (modalId === 'modal-add-word') closeAddWordModal();
          else if (modalId === 'premade-modal') closePremadeModal();
          else if (modalId === 'modal-import-report') closeImportReportModal();
        }
      });
    }
  });

  refreshIcons(document);

  document.addEventListener('keydown', handleModalFocusTrapKeydown);
  document.addEventListener('keydown', handleGlobalKeydown);

  if (window.VocabAuth && typeof window.VocabAuth.init === 'function') {
    window.VocabAuth.init({
      onAuthenticated: () => {
        resetUserSessionState();
        reloadUserPreferencesAndBootstrap();
      },
      onSignedOut: () => {
        resetUserSessionState();
      },
    });
  } else {
    reloadUserPreferencesAndBootstrap();
  }
});

function handleGlobalKeydown(e) {
  // Close open modal on Escape (even if focus is currently inside an input)
  if (e.key === 'Escape') {
    closeAllModals();
    return;
  }

  // Ignore shortcuts when already handled
  if (e.defaultPrevented) return;
  const textInputSelector = 'input, textarea, select, [contenteditable="true"], [contenteditable=""]';
  if ((e.target && typeof e.target.closest === 'function' && e.target.closest(textInputSelector)) ||
      (document.activeElement && typeof document.activeElement.closest === 'function' && document.activeElement.closest(textInputSelector))) {
    return;
  }
  const isActivationKey = e.code === 'Space' || e.key === ' ' || e.code === 'Enter' || e.key === 'Enter';
  if (isActivationKey) {
    const interactiveSelector = 'button, a[href], [role="button"], [role="tab"], summary';
    if ((e.target && typeof e.target.closest === 'function' && e.target.closest(interactiveSelector)) ||
        (document.activeElement && typeof document.activeElement.closest === 'function' && document.activeElement.closest(interactiveSelector))) {
      return;
    }
  }
  // Ignore shortcuts with modifier keys (Ctrl, Alt, Meta)
  if (e.ctrlKey || e.altKey || e.metaKey) return;

  // If any modal is open, ignore learning shortcuts
  const openModal = document.querySelector('#modal-upload:not(.hidden), #modal-settings:not(.hidden), #modal-add-word:not(.hidden), #premade-modal:not(.hidden), #modal-import-report:not(.hidden)');
  if (openModal) return;

  const activePane = document.querySelector('.tab-pane:not(.hidden)');
  if (!activePane) return;

  if (activePane.id === 'pane-flashcards') {
    if (e.code === 'Space') {
      e.preventDefault();
      flipCurrentCard();
    } else if (e.code === 'ArrowRight') {
      nextCard();
    } else if (e.code === 'ArrowLeft') {
      prevCard();
    } else if (e.key === '1') {
      rateCard(1);
    } else if (e.key === '2') {
      rateCard(2);
    } else if (e.key === '3') {
      rateCard(3);
    } else if (e.key === '4') {
      rateCard(4);
    } else if (e.key === '5') {
      rateCard(5);
    }
  } else if (activePane.id === 'pane-srs') {
    if (e.code === 'Space') {
      e.preventDefault();
      if (!state.isSrsRevealed) revealSrsAnswer();
    } else if (state.isSrsRevealed) {
      if (e.key === '1') submitSrsReview(1);
      else if (e.key === '2') submitSrsReview(2);
      else if (e.key === '3') submitSrsReview(3);
      else if (e.key === '4') submitSrsReview(4);
      else if (e.key === '5') submitSrsReview(5);
    }
  } else if (activePane.id === 'pane-quiz') {
    if (state.quizMode && state.quizMode !== 'normal') {
      const trapNextBtn = document.getElementById('trap-quiz-next-btn');
      if (trapNextBtn && !trapNextBtn.classList.contains('hidden')) {
        if (e.code === 'Enter' || e.code === 'Space') {
          e.preventDefault();
          nextTrapQuizQuestion();
          return;
        }
      }
      const trapButtons = document.querySelectorAll('.trap-opt-btn');
      if (trapButtons.length > 0 && !trapButtons[0].disabled) {
        let optIdx = -1;
        const key = e.key.toUpperCase();
        if (key === 'A' || key === '1') optIdx = 0;
        else if (key === 'B' || key === '2') optIdx = 1;
        else if (key === 'C' || key === '3') optIdx = 2;
        else if (key === 'D' || key === '4') optIdx = 3;
        if (optIdx >= 0 && optIdx < trapButtons.length) {
          e.preventDefault();
          trapButtons[optIdx].click();
        }
      }
      return;
    }
    const nextBtn = document.getElementById('quiz-next-btn');
    if (nextBtn && !nextBtn.classList.contains('hidden')) {
      if (e.code === 'Enter' || e.code === 'Space') {
        e.preventDefault();
        nextQuizQuestion();
        return;
      }
    }
    const optButtons = document.querySelectorAll('.quiz-opt-btn');
    if (optButtons.length > 0 && !optButtons[0].disabled) {
      let optIdx = -1;
      const key = e.key.toUpperCase();
      if (key === 'A' || key === '1') optIdx = 0;
      else if (key === 'B' || key === '2') optIdx = 1;
      else if (key === 'C' || key === '3') optIdx = 2;
      else if (key === 'D' || key === '4') optIdx = 3;
      if (optIdx >= 0 && optIdx < optButtons.length) {
        e.preventDefault();
        optButtons[optIdx].click();
      }
    }
  } else if (activePane.id === 'pane-fill') {
    const nextBtn = document.getElementById('fill-next-btn');
    if (nextBtn && !nextBtn.classList.contains('hidden')) {
      if (e.code === 'Enter' || e.code === 'Space') {
        e.preventDefault();
        nextFillQuestion();
      }
    }
  }
}

// ==========================================
// Navigation & Tab Management (Vertx 6-Group + 10-Tab Rail + Sub-Pills)
// ==========================================
const TAB_TO_GROUP = {
  flashcards: 'flashcards',
  srs: 'srs',
  quiz: 'practice',
  fill: 'practice',
  match: 'practice',
  thesaurus: 'ai',
  translator: 'ai',
  topics: 'ai',
  reader: 'reader',
  manage: 'manage',
};

state.lastGroupTab = {
  practice: 'quiz',
  ai: 'thesaurus',
};

function syncNavBadgeMirrors() {
  const navSrs = document.getElementById('nav-badge-srs');
  const navTotal = document.getElementById('nav-badge-total');
  const srsVal = navSrs ? navSrs.textContent.trim() || '0' : '0';
  const totalVal = navTotal ? navTotal.textContent.trim() || '0' : '0';

  document.querySelectorAll('[data-mirror-badge="srs"]').forEach((el) => {
    el.textContent = srsVal;
  });
  document.querySelectorAll('[data-mirror-badge="total"]').forEach((el) => {
    el.textContent = totalVal;
  });
}

function switchGroupTab(groupName) {
  if (groupName === 'practice') {
    const nextTab = ['quiz', 'fill', 'match'].includes(state.lastGroupTab?.practice)
      ? state.lastGroupTab.practice
      : 'quiz';
    switchTab(nextTab);
    return;
  }
  if (groupName === 'ai') {
    const nextTab = ['thesaurus', 'translator', 'topics'].includes(state.lastGroupTab?.ai)
      ? state.lastGroupTab.ai
      : 'thesaurus';
    switchTab(nextTab);
    return;
  }
  switchTab(groupName);
}

function openQuickVocabSearch() {
  switchTab('manage');
  window.requestAnimationFrame(() => {
    const searchInput = document.getElementById('vocab-search-input');
    if (searchInput) searchInput.focus();
  });
}

function switchTab(tabName) {
  // Clear match timer & timeouts when navigating away
  if (tabName !== 'match') {
    if (state.matchTimerInterval) {
      clearInterval(state.matchTimerInterval);
      state.matchTimerInterval = null;
    }
    clearMatchTimeouts();
  }

  // Clear SRS typing timer when leaving SRS mode
  if (tabName !== 'srs') {
    if (typeof srsTypingTimeout !== 'undefined' && srsTypingTimeout) {
      clearTimeout(srsTypingTimeout);
      srsTypingTimeout = null;
    }
  }

  // Abort pending Thesaurus lookup if navigating away
  if (tabName !== 'thesaurus' && typeof thesaurusAbortCtrl !== 'undefined' && thesaurusAbortCtrl) {
    thesaurusAbortCtrl.abort();
    thesaurusAbortCtrl = null;
  }

  // Abort pending Reader document loading & lookup if navigating away
  if (tabName !== 'reader') {
    if (typeof readerAbortCtrl !== 'undefined' && readerAbortCtrl) {
      readerAbortCtrl.abort();
      readerAbortCtrl = null;
    }
    abortAsyncFlow('lookupWord');
  }

  // Abort pending tab-specific Quiz / Topic Search / Translator flows on tab switch
  if (tabName !== 'quiz') abortAsyncFlow('trapQuiz');
  if (tabName !== 'topics') {
    abortAsyncFlow('topicSearch');
    if (typeof topicSearchState !== 'undefined') topicSearchState.isLoading = false;
  }
  if (tabName !== 'translator') {
    abortAsyncFlow('smartTranslation');
    if (typeof translatorState !== 'undefined') translatorState.isLoading = false;
  }

  // Clear pending vocab filter debounce timer
  if (tabName !== 'manage' && typeof vocabDebounceTimer !== 'undefined' && vocabDebounceTimer) {
    clearTimeout(vocabDebounceTimer);
    vocabDebounceTimer = null;
  }

  // Remember most recent sub-tab for Practice & AI Lookup groups
  if (!state.lastGroupTab) {
    state.lastGroupTab = { practice: 'quiz', ai: 'thesaurus' };
  }
  const activeGroup = TAB_TO_GROUP[tabName] || 'flashcards';
  if (activeGroup === 'practice') state.lastGroupTab.practice = tabName;
  if (activeGroup === 'ai') state.lastGroupTab.ai = tabName;

  // Update Left Icon Rail 10 Tab buttons + ARIA selected state
  document.querySelectorAll('.tab-btn').forEach(btn => {
    btn.classList.remove('active');
    btn.setAttribute('aria-selected', 'false');
  });
  const activeBtn = document.getElementById(`tab-btn-${tabName}`);
  if (activeBtn) {
    activeBtn.classList.add('active');
    activeBtn.setAttribute('aria-selected', 'true');
  }

  // Sync Floating Topbar 6-group pill bar
  let activeGroupBtn = null;
  document.querySelectorAll('#vertx-top-groups [data-group]').forEach((btn) => {
    const isMatch = btn.getAttribute('data-group') === activeGroup;
    btn.classList.toggle('is-active', isMatch);
    if (isMatch) {
      btn.setAttribute('aria-current', 'page');
      activeGroupBtn = btn;
    } else {
      btn.removeAttribute('aria-current');
    }
  });

  // Sync contextual sub-pill bars (Practice & AI Lookup)
  const practiceSubnav = document.getElementById('vertx-subnav-practice');
  if (practiceSubnav) {
    practiceSubnav.classList.toggle('hidden', activeGroup !== 'practice');
    practiceSubnav.querySelectorAll('[data-subtab]').forEach((btn) => {
      const isSub = btn.getAttribute('data-subtab') === tabName;
      btn.classList.toggle('is-active', isSub);
      btn.setAttribute('aria-selected', isSub ? 'true' : 'false');
    });
  }
  const aiSubnav = document.getElementById('vertx-subnav-ai');
  if (aiSubnav) {
    aiSubnav.classList.toggle('hidden', activeGroup !== 'ai');
    aiSubnav.querySelectorAll('[data-subtab]').forEach((btn) => {
      const isSub = btn.getAttribute('data-subtab') === tabName;
      btn.classList.toggle('is-active', isSub);
      btn.setAttribute('aria-selected', isSub ? 'true' : 'false');
    });
  }

  // Show 4 Bento KPI strip only on default Flashcards tab to give full vertical room on the other 9 tabs
  const kpiStrip = document.getElementById('vertx-kpi-strip');
  if (kpiStrip) {
    kpiStrip.classList.toggle('hidden', tabName !== 'flashcards');
  }

  // Hide all panes
  document.querySelectorAll('.tab-pane').forEach(p => p.classList.add('hidden'));

  // Show selected pane
  const pane = document.getElementById(`pane-${tabName}`);
  if (pane) pane.classList.remove('hidden');

  // Trigger mode-specific initializers
  if (tabName === 'flashcards') {
    renderFlashcard();
  } else if (tabName === 'srs') {
    initSrsSession();
  } else if (tabName === 'quiz') {
    initQuiz();
  } else if (tabName === 'fill') {
    initFillBlank();
  } else if (tabName === 'match') {
    startMatchGame();
  } else if (tabName === 'thesaurus') {
    initThesaurus();
  } else if (tabName === 'translator') {
    initTranslator();
  } else if (tabName === 'topics') {
    const inp = document.getElementById('topic-search-input');
    if (inp) inp.focus();
  } else if (tabName === 'manage') {
    renderVocabTable();
  }

  refreshIcons(pane || document);

  // Sync sidebar glider & pane entrance motion
  window.VocabUI?.updateSidebarGlider?.(tabName);
  window.VocabUI?.animatePaneEntrance?.(tabName);

  // Keep active group centered inside horizontal mobile topbar strip without vertically scrolling the window
  if (window.innerWidth <= 900 && activeGroupBtn && typeof activeGroupBtn.scrollIntoView === 'function') {
    activeGroupBtn.scrollIntoView({ behavior: 'smooth', block: 'nearest', inline: 'center' });
  }
}

// ==========================================
// API Calls & Data Fetching
// ==========================================
let _prevMasteredWords = null;

async function loadStats() {
  try {
    const res = await authFetch('/api/stats');
    const data = await res.json();
    const totalWords = Number(data.total_words) || 0;
    const dueReviews = Number(data.due_reviews) || 0;
    const learningWords = Number(data.learning_words) || 0;
    const nextMastered = Number(data.mastered_words) || 0;

    document.getElementById('stat-total').textContent = totalWords;
    document.getElementById('stat-due').textContent = dueReviews;
    document.getElementById('stat-learning').textContent = learningWords;
    document.getElementById('stat-mastered').textContent = nextMastered;

    const dueProgressEl = document.getElementById('kpi-due-progress');
    if (dueProgressEl) {
      const reviewedRatio = totalWords > 0
        ? Math.max(8, Math.min(100, Math.round(((totalWords - dueReviews) / totalWords) * 100)))
        : 0;
      dueProgressEl.style.width = `${reviewedRatio}%`;
    }

    if (_prevMasteredWords !== null && nextMastered > _prevMasteredWords) {
      window.VocabUI?.triggerCelebrateBurst?.('#stat-mastered');
    }
    _prevMasteredWords = nextMastered;

    const navSrs = document.getElementById('nav-badge-srs');
    if (navSrs) navSrs.textContent = dueReviews;
    const navTotal = document.getElementById('nav-badge-total');
    if (navTotal) navTotal.textContent = totalWords;
    syncNavBadgeMirrors();
  } catch (err) {
    console.error('Error fetching stats:', err);
  }
}

// ==========================================
// Smart Deck Filter & Deck Tree State
// ==========================================
const EXAM_FILTER_STORAGE_KEY = 'vm.examFilter';
const PHRASE9_POS_SET = new Set(['n.p', 'phr.v', 'idiom', 'adj.p', 'v.p']);

function loadStoredExamFilter() {
  try {
    const raw = userStorageGet(EXAM_FILTER_STORAGE_KEY);
    if (!raw) return { deck: '', section: '', group: '', crossOnly: false };
    const parsed = JSON.parse(raw);
    return {
      deck: typeof parsed.deck === 'string' ? parsed.deck : '',
      section: typeof parsed.section === 'string' ? parsed.section : '',
      group: parsed.group === 'phrase9' ? 'phrase9' : '',
      crossOnly: Boolean(parsed.crossOnly),
    };
  } catch (e) {
    return { deck: '', section: '', group: '', crossOnly: false };
  }
}

function saveExamFilter(f) {
  try {
    userStorageSet(EXAM_FILTER_STORAGE_KEY, JSON.stringify({
      deck: f.deck || '',
      section: f.section || '',
      group: f.group || '',
      crossOnly: Boolean(f.crossOnly),
    }));
  } catch (e) { /* ignore storage quota errors */ }
}

state.examFilter = loadStoredExamFilter();
state.examDeckTree = null;
state.fillMode = 'normal';

function getActiveExamFilterQuery() {
  const f = state.examFilter || {};
  const params = new URLSearchParams();
  if (f.deck) params.set('deck', f.deck);
  if (f.section) params.set('section', f.section);
  if (f.group) params.set('group', f.group);
  if (f.crossOnly) params.set('cross_only', 'true');
  return params.toString();
}

function buildFilteredApiUrl(baseUrl) {
  const qs = getActiveExamFilterQuery();
  if (!qs) return baseUrl;
  return baseUrl.includes('?') ? `${baseUrl}&${qs}` : `${baseUrl}?${qs}`;
}

async function loadExamDeckTree() {
  try {
    const res = await authFetch('/api/decks/tree');
    if (!res.ok) return null;
    const tree = await res.json();
    state.examDeckTree = tree;

    const decks = Array.isArray(tree.decks) ? tree.decks : [];
    const f = state.examFilter || { deck: '', section: '', group: '', crossOnly: false };

    // Auto-reset if stored deck no longer exists
    if (f.deck && !decks.some(d => d.deck === f.deck)) {
      f.deck = '';
      f.section = '';
      saveExamFilter(f);
    } else if (f.deck && f.section) {
      const curDeck = decks.find(d => d.deck === f.deck);
      const secs = (curDeck && Array.isArray(curDeck.sections)) ? curDeck.sections : [];
      if (!secs.some(s => s.section === f.section)) {
        f.section = '';
        saveExamFilter(f);
      }
    }
    state.examFilter = f;
    renderExamFilterBar();
    renderImportedDecksInModal();
    return tree;
  } catch (err) {
    console.error('Error loading deck tree:', err);
    return null;
  }
}

function renderExamFilterBar() {
  const bar = document.getElementById('exam-filter-bar');
  const decksWrap = document.getElementById('exam-filter-decks');
  const sectionSel = document.getElementById('exam-filter-section');
  const quickWrap = document.getElementById('exam-filter-quick');
  if (!bar || !decksWrap || !sectionSel || !quickWrap) return;

  const tree = state.examDeckTree;
  const decks = (tree && Array.isArray(tree.decks)) ? tree.decks : [];
  if (decks.length === 0) {
    bar.classList.add('hidden');
    return;
  }
  bar.classList.remove('hidden');

  const f = state.examFilter || { deck: '', section: '', group: '', crossOnly: false };
  const hasAnyFilter = Boolean(f.deck || f.section || f.group || f.crossOnly);

  if (decks.length > 6) {
    const searchVal = state.examDeckSearch || '';
    const optsHtml = buildExamDeckSelectOptionsHtml(decks, f.deck, searchVal);
    const existingSearch = document.getElementById('exam-deck-search');
    const existingSelect = document.getElementById('exam-deck-select');
    if (existingSearch && existingSelect && decksWrap.contains(existingSearch) && decksWrap.contains(existingSelect)) {
      if (document.activeElement !== existingSearch && existingSearch.value !== searchVal) {
        existingSearch.value = searchVal;
      }
      existingSelect.innerHTML = optsHtml;
    } else {
      decksWrap.innerHTML = `
        <input type="search" id="exam-deck-search" value="${escapeHtml(searchVal)}" oninput="onExamDeckSearchInput(this.value)" placeholder="Tìm bộ đề..." class="vertx-input text-xs py-1.5 px-3 w-36">
        <select id="exam-deck-select" onchange="setExamFilterDeck(this.value)" aria-label="Chọn bộ đề" class="vertx-select text-xs font-semibold py-1.5 px-2.5 cursor-pointer">${optsHtml}</select>
      `;
    }
  } else {
    const allBtn = `<button type="button" onclick="setExamFilterDeck('')" class="vertx-chip ${!f.deck ? 'is-active' : ''}">Tất cả</button>`;
    const deckBtns = decks.map(d => {
      const isAct = f.deck === d.deck;
      return `<button type="button" data-deck="${escapeHtml(d.deck)}" onclick="setExamFilterDeck(this.getAttribute('data-deck'))" class="vertx-chip ${isAct ? 'is-active' : ''}">${escapeHtml(d.label || d.deck)} <span class="opacity-75">(${Number(d.total) || 0})</span></button>`;
    }).join('');
    decksWrap.innerHTML = allBtn + deckBtns;
  }

  // Section selector (shown only when a deck is active AND has sections)
  const activeDeckObj = f.deck ? decks.find(d => d.deck === f.deck) : null;
  const sections = (activeDeckObj && Array.isArray(activeDeckObj.sections)) ? activeDeckObj.sections : [];
  if (sections.length > 0) {
    sectionSel.classList.remove('hidden');
    sectionSel.innerHTML = `<option value="">Tất cả phần</option>` +
      sections.map(s =>
        `<option value="${escapeHtml(s.section)}" ${f.section === s.section ? 'selected' : ''}>${escapeHtml(s.label || s.section)} (${Number(s.total) || 0})</option>`
      ).join('');
  } else {
    sectionSel.classList.add('hidden');
    sectionSel.innerHTML = '';
  }

  // Quick chips: phrase9 and cross_exam (only shown when > 0)
  let quickHtml = '';
  const p9Total = Number(tree?.phrase9?.total) || 0;
  const cxTotal = Number(tree?.cross_exam?.total) || 0;
  if (p9Total > 0) {
    const isP9 = f.group === 'phrase9';
    quickHtml += `<button type="button" onclick="toggleExamFilterGroup('phrase9')" class="vertx-chip ${isP9 ? 'is-active' : ''}">Cụm từ (${p9Total})</button>`;
  }
  if (cxTotal > 0) {
    const isCx = Boolean(f.crossOnly);
    quickHtml += `<button type="button" onclick="toggleExamFilterCross()" class="vertx-chip ${isCx ? 'is-active' : ''}">Lặp nhiều bộ (${cxTotal})</button>`;
  }
  quickWrap.innerHTML = quickHtml;

  const clearBtn = document.getElementById('exam-filter-clear-btn');
  if (clearBtn) {
    clearBtn.classList.toggle('hidden', !hasAnyFilter);
  }
}

function buildExamDeckSelectOptionsHtml(decks, activeDeck, searchVal) {
  const query = (searchVal || '').toLowerCase();
  const filteredDecks = query
    ? decks.filter(d => (d.label || d.deck).toLowerCase().includes(query))
    : decks;
  const totalAll = decks.reduce((acc, d) => acc + (d.total || 0), 0);
  return `<option value="">Tất cả (${totalAll})</option>` +
    filteredDecks.map(d =>
      `<option value="${escapeHtml(d.deck)}" ${activeDeck === d.deck ? 'selected' : ''}>${escapeHtml(d.label || d.deck)} (${Number(d.total) || 0})</option>`
    ).join('');
}

function onExamDeckSearchInput(val) {
  state.examDeckSearch = val || '';
  const selectEl = document.getElementById('exam-deck-select');
  if (selectEl) {
    const tree = state.examDeckTree;
    const decks = (tree && Array.isArray(tree.decks)) ? tree.decks : [];
    const f = state.examFilter || { deck: '', section: '', group: '', crossOnly: false };
    selectEl.innerHTML = buildExamDeckSelectOptionsHtml(decks, f.deck, state.examDeckSearch);
  } else {
    renderExamFilterBar();
  }
}

async function applyExamFilterChange() {
  saveExamFilter(state.examFilter);
  renderExamFilterBar();
  state.currentCardIndex = 0;
  await loadWords();
  const activePane = document.querySelector('.tab-pane:not(.hidden)');
  if (!activePane) return;
  if (activePane.id === 'pane-srs') initSrsSession();
  else if (activePane.id === 'pane-quiz') initQuiz();
  else if (activePane.id === 'pane-fill') initFillBlank();
  else if (activePane.id === 'pane-match') startMatchGame();
  else if (activePane.id === 'pane-manage') renderVocabTable();
}

function setExamFilterDeck(deckSlug) {
  state.examFilter.deck = deckSlug || '';
  state.examFilter.section = '';
  applyExamFilterChange();
}

function onExamSectionChange(secSlug) {
  state.examFilter.section = secSlug || '';
  applyExamFilterChange();
}

function toggleExamFilterGroup(groupName) {
  state.examFilter.group = (state.examFilter.group === groupName) ? '' : groupName;
  applyExamFilterChange();
}

function toggleExamFilterCross() {
  state.examFilter.crossOnly = !state.examFilter.crossOnly;
  applyExamFilterChange();
}

function clearExamFilter() {
  state.examDeckSearch = '';
  state.examFilter = { deck: '', section: '', group: '', crossOnly: false };
  saveExamFilter(state.examFilter);
  return applyExamFilterChange();
}

function selectImportedDeckNode(deckSlug, sectionSlug) {
  state.examFilter = {
    deck: deckSlug || '',
    section: sectionSlug || '',
    group: '',
    crossOnly: false,
  };
  closePremadeModal();
  applyExamFilterChange().then(() => switchTab('flashcards'));
}

function renderImportedDecksInModal() {
  const sec = document.getElementById('premade-imported-decks-section');
  const treeEl = document.getElementById('premade-imported-decks-tree');
  if (!sec || !treeEl) return;

  const tree = state.examDeckTree;
  const decks = (tree && Array.isArray(tree.decks)) ? tree.decks : [];
  if (decks.length === 0) {
    sec.classList.add('hidden');
    treeEl.innerHTML = '';
    return;
  }

  sec.classList.remove('hidden');
  treeEl.innerHTML = decks.map(d => {
    const total = Number(d.total) || 0;
    const mastered = Number(d.mastered) || 0;
    const trapReady = Number(d.trap_ready) || 0;
    const pct = total > 0 ? Math.round((mastered / total) * 100) : 0;
    const secs = Array.isArray(d.sections) ? d.sections : [];
    const secsHtml = secs.length
      ? `<div class="mt-2 pl-2 border-l-2 border-indigo-200 dark:border-indigo-900/60 flex flex-wrap gap-1.5">${secs.map(s =>
          `<button type="button" data-deck="${escapeHtml(d.deck)}" data-section="${escapeHtml(s.section)}" onclick="selectImportedDeckNode(this.getAttribute('data-deck'), this.getAttribute('data-section'))" class="px-2 py-0.5 rounded-lg text-[11px] font-semibold bg-slate-100 dark:bg-zinc-800 hover:bg-indigo-100 dark:hover:bg-indigo-950/60 text-slate-700 dark:text-zinc-200 transition cursor-pointer">${escapeHtml(s.label || s.section)} (${Number(s.mastered) || 0}/${Number(s.total) || 0})</button>`
        ).join('')}</div>`
      : '';

    return `
      <div class="p-3 rounded-2xl border border-slate-200 dark:border-zinc-800 bg-slate-50/70 dark:bg-zinc-900/50">
        <button type="button" data-deck="${escapeHtml(d.deck)}" onclick="selectImportedDeckNode(this.getAttribute('data-deck'), '')" class="w-full text-left flex items-center justify-between gap-2 cursor-pointer group">
          <div class="min-w-0">
            <p class="font-bold text-sm text-slate-800 dark:text-zinc-100 group-hover:text-indigo-600 dark:group-hover:text-indigo-400 truncate">${escapeHtml(d.label || d.deck)}</p>
            <p class="text-[11px] text-slate-500 dark:text-zinc-400 mt-0.5">Thành thạo ${mastered}/${total} · Bẫy sẵn sàng: ${trapReady}</p>
          </div>
          <span class="text-xs font-bold text-indigo-600 dark:text-indigo-400">${pct}%</span>
        </button>
        <div class="w-full h-1.5 bg-slate-200 dark:bg-zinc-800 rounded-full overflow-hidden mt-2">
          <div class="h-full bg-emerald-500 rounded-full" style="width:${pct}%"></div>
        </div>
        ${secsHtml}
      </div>
    `;
  }).join('');
}

async function loadWords() {
  const { signal, seq } = beginAsyncFlow('loadWords');
  try {
    const res = await authFetch(buildFilteredApiUrl('/api/words'), { signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!isFlowCurrent('loadWords', seq)) return;
    state.words = data.words || [];
    const navTotal = document.getElementById('nav-badge-total');
    if (navTotal) navTotal.textContent = state.words.length;
    syncNavBadgeMirrors();
    renderFlashcard();
    renderVocabTable();
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    if (!isFlowCurrent('loadWords', seq)) return;
    console.error('Error fetching words:', err);
    const tbody = document.getElementById('vocab-table-body');
    if (tbody && (!state.words || state.words.length === 0)) {
      tbody.innerHTML = `
        <tr>
          <td colspan="7" class="py-12 text-center text-rose-500 dark:text-rose-400">
            <div class="flex flex-col items-center justify-center gap-2.5">
              <span class="font-semibold text-sm">Không thể tải danh sách từ vựng từ máy chủ.</span>
              <button onclick="loadWords()" class="px-3.5 py-1.5 bg-indigo-50 dark:bg-zinc-800 text-indigo-600 dark:text-indigo-400 text-xs font-bold rounded-xl hover:bg-indigo-100 transition cursor-pointer">Thử lại</button>
            </div>
          </td>
        </tr>
      `;
    }
  }
}

async function loadDocuments() {
  try {
    const res = await authFetch('/api/documents');
    const data = await res.json();
    const select = document.getElementById('reader-doc-select');
    if (!select) return;
    select.innerHTML = '<option value="">-- Chọn tài liệu đã tải lên --</option>';
    data.documents.forEach(doc => {
      const opt = document.createElement('option');
      opt.value = doc.id;
      opt.textContent = `${doc.filename} (${doc.word_count} từ)`;
      select.appendChild(opt);
    });
  } catch (err) {
    console.error('Error loading documents:', err);
  }
}

// ==========================================
// Unified Audio & TTS Manager (Web Audio API + DOM Audio + Web Speech)
// ==========================================
let audioCtx = null;

function getAudioContext() {
  if (!audioCtx) {
    const AudioContextClass = window.AudioContext || window.webkitAudioContext;
    if (AudioContextClass) {
      audioCtx = new AudioContextClass();
    }
  }
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
  return audioCtx;
}

// Tự động mở khóa AudioContext khi người dùng chạm/click vào bất kỳ đâu trên trang
document.addEventListener('click', () => {
  if (audioCtx && audioCtx.state === 'suspended') {
    audioCtx.resume().catch(() => {});
  }
}, { passive: true });

const ttsManager = {
  fetchCtrl: null,
  webAudioSource: null,
  activeBlobUrl: null,
  activeUtterance: null,
  seq: 0,

  stopAll() {
    this.seq += 1;
    if (this.fetchCtrl) {
      try { this.fetchCtrl.abort(); } catch (_) {}
      this.fetchCtrl = null;
    }
    if (this.webAudioSource) {
      try {
        this.webAudioSource.stop();
        this.webAudioSource.disconnect();
      } catch (_) {}
      this.webAudioSource = null;
    }
    const player = document.getElementById('global-tts-audio');
    if (player) {
      try {
        player.pause();
        player.currentTime = 0;
        player.removeAttribute('src');
        player.load();
      } catch (_) {}
    }
    if (this.activeBlobUrl) {
      try { URL.revokeObjectURL(this.activeBlobUrl); } catch (_) {}
      this.activeBlobUrl = null;
    }
    if ('speechSynthesis' in window) {
      try { window.speechSynthesis.cancel(); } catch (_) {}
    }
    this.activeUtterance = null;
  },

  async playWithWebAudio(audioUrl, signal, seq) {
    const ctx = getAudioContext();
    if (!ctx) throw new Error('AudioContext không được hỗ trợ');
    if (ctx.state === 'suspended') {
      await ctx.resume();
    }
    const res = await authFetch(audioUrl, { signal });
    if (!res.ok) throw new Error(`Lỗi máy chủ TTS (HTTP ${res.status})`);
    const arrayBuf = await res.arrayBuffer();
    if (this.seq !== seq || (signal && signal.aborted)) return null;
    if (!arrayBuf || arrayBuf.byteLength < 50) {
      throw new Error('Dữ liệu âm thanh nhận được không hợp lệ');
    }
    const audioBuf = await new Promise((resolve, reject) => {
      ctx.decodeAudioData(arrayBuf.slice(0), resolve, (err) => {
        reject(err || new Error('Không thể giải mã file MP3'));
      });
    });
    if (this.seq !== seq || (signal && signal.aborted)) return null;
    const source = ctx.createBufferSource();
    source.buffer = audioBuf;
    source.connect(ctx.destination);
    this.webAudioSource = source;
    source.onended = () => {
      if (this.webAudioSource === source) this.webAudioSource = null;
    };
    source.start(0);
    return source;
  },

  async playWithDomAudio(audioUrl, seq, signal) {
    if (this.seq !== seq) return null;
    let player = document.getElementById('global-tts-audio');
    if (!player) {
      player = new Audio();
      player.id = 'global-tts-audio';
      document.body.appendChild(player);
    }
    try {
      player.pause();
      player.currentTime = 0;
    } catch (_) {}

    let srcToPlay = audioUrl;
    let createdBlobUrl = null;
    if (typeof audioUrl === 'string' && audioUrl.startsWith('/api/')) {
      const res = await authFetch(audioUrl, { signal });
      if (!res.ok) throw new Error(`Lỗi máy chủ TTS (HTTP ${res.status})`);
      const blob = await res.blob();
      if (this.seq !== seq || (signal && signal.aborted)) return null;
      if (this.activeBlobUrl) {
        try { URL.revokeObjectURL(this.activeBlobUrl); } catch (_) {}
      }
      createdBlobUrl = URL.createObjectURL(blob);
      this.activeBlobUrl = createdBlobUrl;
      srcToPlay = createdBlobUrl;
    }

    const cleanupBlob = () => {
      if (createdBlobUrl && this.activeBlobUrl === createdBlobUrl) {
        try { URL.revokeObjectURL(createdBlobUrl); } catch (_) {}
        this.activeBlobUrl = null;
      }
    };
    player.onended = cleanupBlob;
    player.onerror = cleanupBlob;
    player.src = srcToPlay;
    try {
      return await player.play();
    } catch (err) {
      cleanupBlob();
      throw err;
    }
  },

  speakWebSpeech(text, lang, rate = 0.9) {
    if (!('speechSynthesis' in window)) {
      showToast('Thiết bị không hỗ trợ phát âm');
      return;
    }
    try {
      window.speechSynthesis.cancel();
      if (window.speechSynthesis.paused) {
        window.speechSynthesis.resume();
      }
      const utterance = new SpeechSynthesisUtterance(text);
      this.activeUtterance = utterance;
      utterance.lang = lang || 'en-US';
      utterance.rate = rate;
      utterance.onend = () => { if (this.activeUtterance === utterance) this.activeUtterance = null; };
      utterance.onerror = (e) => {
        console.error('Web Speech error:', e);
        if (this.activeUtterance === utterance) this.activeUtterance = null;
      };
      window.VocabUI?.triggerAudioWave?.(Math.min(4500, Math.max(1200, (text || '').length * 90)));
      window.speechSynthesis.speak(utterance);
    } catch (e) {
      console.error('Speech synthesis error:', e);
    }
  },

  async speak(text, langOverride = null, options = {}) {
    if (!text) return;
    const clean = String(text).trim();
    if (!clean) return;

    this.stopAll();
    const seq = this.seq;
    const targetLang = langOverride || state.ttsVoice || 'en-US';

    if (options.webSpeechOnly) {
      this.speakWebSpeech(clean, targetLang, options.rate || 0.95);
      return;
    }

    const encodedText = encodeURIComponent(clean);
    const audioUrl = `/api/tts?text=${encodedText}&lang=${encodeURIComponent(targetLang)}`;
    const ctrl = new AbortController();
    this.fetchCtrl = ctrl;

    // Ưu tiên 1: Web Audio API
    try {
      await this.playWithWebAudio(audioUrl, ctrl.signal, seq);
      if (this.seq !== seq) return;
      window.VocabUI?.triggerAudioWave?.(Math.min(4500, Math.max(1200, clean.length * 90)));
      return;
    } catch (errWebAudio) {
      if ((errWebAudio && errWebAudio.name === 'AbortError') || this.seq !== seq) return;
      console.warn('Web Audio API gặp sự cố, chuyển sang DOM Audio:', errWebAudio);
    }

    if (this.seq !== seq) return;

    // Ưu tiên 2: DOM Audio Player
    try {
      await this.playWithDomAudio(audioUrl, seq, ctrl.signal);
      if (this.seq !== seq) return;
      window.VocabUI?.triggerAudioWave?.(Math.min(4500, Math.max(1200, clean.length * 90)));
      return;
    } catch (errDom) {
      if (this.seq !== seq) return;
      console.warn('DOM Audio gặp sự cố, chuyển sang Web Speech Fallback:', errDom);
    }

    if (this.seq !== seq) return;

    // Ưu tiên 3: Web Speech API
    this.speakWebSpeech(clean, targetLang, options.rate || 0.9);
  }
};

async function speakText(text, langOverride = null) {
  return ttsManager.speak(text, langOverride);
}

function speakWithWebSpeech(text, lang) {
  ttsManager.stopAll();
  ttsManager.speakWebSpeech(text, lang, 0.9);
}

// Kiểm tra loa máy tính bằng tiếng chuông tổng hợp (Không cần mạng, không cần file)
function testSpeakerBeep() {
  const diag = document.getElementById('tts-diagnostic-msg');
  try {
    const ctx = getAudioContext();
    if (ctx.state === 'suspended') {
      ctx.resume().catch(() => {});
    }

    const osc = ctx.createOscillator();
    const gain = ctx.createGain();
    osc.type = 'sine';
    osc.frequency.setValueAtTime(587.33, ctx.currentTime); // Nốt D5
    osc.frequency.setValueAtTime(880, ctx.currentTime + 0.12); // Nốt A5

    gain.gain.setValueAtTime(0.25, ctx.currentTime);
    gain.gain.exponentialRampToValueAtTime(0.001, ctx.currentTime + 0.4);

    osc.connect(gain);
    gain.connect(ctx.destination);
    osc.start();
    osc.stop(ctx.currentTime + 0.42);

    showToast('🔔 Đang phát tiếng chuông kiểm tra loa máy tính...');
    if (diag) {
      diag.textContent = '🔔 Đã phát tiếng chuông! Nếu bạn nghe thấy, loa và âm lượng hoạt động tốt 100%.';
      diag.className = 'text-[11px] text-emerald-600 dark:text-emerald-400 mt-1.5 font-medium';
    }
  } catch (err) {
    showToast('Lỗi khi mở thiết bị âm thanh: ' + err.message);
    if (diag) {
      diag.textContent = '⚠️ Trình duyệt chặn thiết bị âm thanh: ' + err.message;
      diag.className = 'text-[11px] text-rose-600 dark:text-rose-400 mt-1.5 font-medium';
    }
  }
}

async function testCurrentTtsVoice() {
  const select = document.getElementById('settings-tts-voice');
  const lang = select ? select.value : (state.ttsVoice || 'en-US');
  const diag = document.getElementById('tts-diagnostic-msg');
  const phrases = {
    'en-US': 'Hello! Welcome to VocabMaster. Ready to learn English?',
    'en-GB': 'Hello! Welcome to VocabMaster. Splendid day to learn vocabulary.',
    'en-AU': 'G\'day! Welcome to VocabMaster. Let\'s practice your vocabulary.'
  };
  const phrase = phrases[lang] || 'Hello! Welcome to VocabMaster.';
  
  showToast(`🔊 Đang phát thử giọng (${lang})...`);
  if (diag) {
    diag.textContent = `🔊 Đang tải luồng âm thanh (${lang})...`;
    diag.className = 'text-[11px] text-indigo-600 dark:text-indigo-400 mt-1.5 font-medium';
  }

  try {
    await speakText(phrase, lang);
    if (diag) {
      diag.textContent = `✅ Đã phát âm thanh giọng (${lang}) thành công!`;
      diag.className = 'text-[11px] text-emerald-600 dark:text-emerald-400 mt-1.5 font-medium';
    }
  } catch (err) {
    if (diag) {
      diag.textContent = `⚠️ Lỗi phát âm: ${err.message}. Kiểm tra xem Tab có bị Mute không.`;
      diag.className = 'text-[11px] text-rose-600 dark:text-rose-400 mt-1.5 font-medium';
    }
  }
}

const GLUED_VN_MAP = {
  'vềnhà': 'về nhà', 'dựán': 'dự án', 'kếtoán': 'kế toán', 'tụtập': 'tụ tập',
  'họhàng': 'họ hàng', 'tựhào': 'tự hào', 'cờbàn': 'cờ bàn', 'thểdục': 'thể dục',
  'sởthích': 'sở thích', 'thểthao': 'thể thao', 'dựbáo': 'dự báo', 'dữliệu': 'dữ liệu',
  'kỹthuật': 'kỹ thuật', 'giữliên': 'giữ liên', 'dễsửdụng': 'dễ sử dụng', 'dịứng': 'dị ứng',
  'chếđộăn': 'chế độ ăn', 'trởnên': 'trở nên', 'nghỉngơi': 'nghỉ ngơi', 'ởnông': 'ở nông',
  'bịnội': 'bị nội', 'trảtiền': 'trả tiền', 'tủlạnh': 'tủ lạnh', 'vệmôi': 'vệ môi',
  'xảrác': 'xả rác', 'tựnhiên': 'tự nhiên', 'ởnước': 'ở nước', 'thuởxưa': 'thuở xưa',
  'đồmặc': 'đồ mặc', 'quảcam': 'quả cam', 'sựrơi': 'sự rơi', 'sựthưởng': 'sự thưởng',
  'sựviệc': 'sự việc', 'sựkiện': 'sự kiện', 'sựdựđoán': 'sự dự đoán', 'sựđi': 'sự đi',
  'giữlại': 'giữ lại', 'nhớđược': 'nhớ được', 'củamình': 'của mình', 'thểchất': 'thể chất',
  'tinhthần': 'tinh thần', 'sứckhỏe': 'sức khỏe', 'bệnhnhân': 'bệnh nhân',
  'thôngbáo': 'thông báo', 'họcsinh': 'học sinh', 'giáoviên': 'giáo viên',
  'đềán': 'đề án', 'từvựng': 'từ vựng', 'sốliệu': 'số liệu', 'thếgiới': 'thế giới',
  'thếkỷ': 'thế kỷ', 'kếhoạch': 'kế hoạch', 'hệthống': 'hệ thống', 'thịtrường': 'thị trường',
  'tổchức': 'tổ chức', 'sửdụng': 'sử dụng', 'nghềnghiệp': 'nghề nghiệp', 'kỳdiệu': 'kỳ diệu',
  'lễhội': 'lễ hội', 'đềcập': 'đề cập', 'đềnghị': 'đề nghị', 'bốtrí': 'bố trí',
  'chỉdẫn': 'chỉ dẫn', 'chỉtrích': 'chỉ trích', 'chỉđường': 'chỉ đường', 'tựtin': 'tự tin',
  'tựđộng': 'tự động', 'hồbơi': 'hồ bơi', 'bểbơi': 'bể bơi', 'cổhọng': 'cổ họng',
  'cờbạc': 'cờ bạc', 'củhành': 'củ hành', 'cửnhân': 'cử nhân', 'trởvề': 'trở về',
  'trởlại': 'trở lại', 'trợlý': 'trợ lý', 'trụsở': 'trụ sở', 'chủnhà': 'chủ nhà',
  'kẻthù': 'kẻ thù', 'nữhoàng': 'nữ hoàng', 'nghệsĩ': 'nghệ sĩ', 'nghỉhưu': 'nghỉ hưu',
  'nghỉviệc': 'nghỉ việc', 'nhỏgiọt': 'nhỏ giọt', 'phủđịnh': 'phủ định', 'quảhạch': 'quả hạch',
  'sởhữu': 'sở hữu', 'sợhãi': 'sợ hãi', 'thịlực': 'thị lực', 'thủđoạn': 'thủ đoạn',
  'thợchụp': 'thợ chụp', 'thểdiện': 'thể diện', 'hồsơ': 'hồ sơ',
  'phụnữ': 'phụ nữ', 'phụhuynh': 'phụ huynh'
};

function cleanVietnamese(text) {
  if (!text) return '';
  const decoded = decodeHtmlEntities(text);
  let s = (decoded.normalize ? decoded.normalize('NFC') : decoded).trim();
  for (const [glued, sep] of Object.entries(GLUED_VN_MAP)) {
    const reg = new RegExp(glued, 'gi');
    s = s.replace(reg, (match) => {
      if (match === match.toUpperCase()) return sep.toUpperCase();
      if (match[0] === match[0].toUpperCase()) return sep.charAt(0).toUpperCase() + sep.slice(1);
      return sep;
    });
  }
  s = s.replace(/(?<!\p{L})(sự|nghỉ|thuở|chỗ|nghề|thợ)(\p{L}{2,})(?!\p{L})/giu, '$1 $2');
  return s.replace(/\s+/g, ' ').trim();
}

function formatQuizChoice(text) {
  if (!text) return '';
  let clean = cleanVietnamese(text);
  // Loại bỏ các định nghĩa phụ dài dòng sau dấu chấm phẩy
  if (clean.includes(';')) {
    clean = clean.split(';')[0].trim();
  }
  // Rút gọn nếu có mệnh đề quá dài sau dấu phẩy
  if (clean.includes(',') && clean.length > 25) {
    clean = clean.split(',')[0].trim();
  }
  clean = clean.replace(/[,;.\s]+$/, '').trim();
  if (!clean) return text;
  // Viết hoa chữ cái đầu ĐỒNG NHẤT cho tất cả 4 phương án
  return clean.charAt(0).toUpperCase() + clean.slice(1);
}

function highlightWordInSentence(sentence, word) {
  if (!sentence || !word) return escapeHtml(sentence || '');
  const rawWordEscaped = String(word).replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  const reg = new RegExp(`\\b(${rawWordEscaped})\\b`, 'gi');
  let lastIdx = 0;
  let parts = [];
  let match;
  let hasMatch = false;
  while ((match = reg.exec(sentence)) !== null) {
    hasMatch = true;
    parts.push(escapeHtml(sentence.slice(lastIdx, match.index)));
    parts.push(`<span class="font-bold not-italic text-indigo-600 dark:text-indigo-400 bg-indigo-100/70 dark:bg-indigo-950/60 px-1.5 py-0.5 rounded-lg border border-indigo-200/50 dark:border-indigo-800/50">${escapeHtml(match[0])}</span>`);
    lastIdx = match.index + match[0].length;
  }
  if (!hasMatch) {
    return escapeHtml(sentence);
  }
  parts.push(escapeHtml(sentence.slice(lastIdx)));
  return parts.join('');
}

function formatCleanSentence(sentence, word) {
  const cleanWord = decodeHtmlEntities(word || '').trim();
  if (!sentence || sentence.trim() === '') {
    return cleanWord ? `The term "${cleanWord}" is frequently used in this context.` : '';
  }
  let s = decodeHtmlEntities(sentence).trim();
  // Nếu câu chứa dấu hiệu mục từ điển thô (phiên âm, Synonym, Antonym, (n):, ...)
  if (s.includes('Synonym:') || s.includes('Antonym:') || /\/[^\/\n]{2,}\//.test(s) || /\((n|v|adj|adv)\)/.test(s) || /:\s*[^\n]+/.test(s)) {
    const cleanMatches = s.match(/[A-Z][a-zA-Z0-9\s,\'\";:-]{15,}\./g);
    if (cleanMatches && cleanMatches.length > 0) {
      if (cleanWord) {
        const escaped = cleanWord.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
        const pat = new RegExp(`\\b${escaped}\\b`, 'i');
        for (const m of cleanMatches) {
          if (pat.test(m) && !m.includes(':') && !/\((n|v|adj|adv)\)/.test(m)) {
            return m.trim();
          }
        }
      }
      for (const m of cleanMatches) {
        if (!m.includes(':') && !/\((n|v|adj|adv)\)/.test(m)) {
          return m.trim();
        }
      }
    }
    return cleanWord ? `The word "${cleanWord}" is an important term in this study.` : '';
  }
  return s.replace(/\([^\)]*[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ][^\)]*\)/g, '').replace(/\s+/g, ' ').trim();
}

// ==========================================
// 1. FLASHCARDS 3D MODE
// ==========================================
function previewSm2Interval(wordObj, quality, mode) {
  const reps = Math.max(0, parseInt(wordObj?.repetitions, 10) || 0);
  const ef = parseFloat(wordObj?.ease_factor) || 2.5;
  const curInt = Math.max(1, parseInt(wordObj?.interval, 10) || 1);
  if (quality < 3) {
    if (mode === 'flashcard') return quality === 1 ? 'Ôn ngay' : 'Sớm';
    return quality === 1 ? 'Hôm nay' : '+1 ngày';
  }
  let nextInt = 1;
  if (reps === 0) nextInt = 1;
  else if (reps === 1) nextInt = 6;
  else nextInt = Math.min(365, Math.max(1, Math.round(curInt * ef)));
  return mode === 'flashcard' ? `Ôn sau ${nextInt}d` : `+${nextInt} ngày`;
}

function renderFlashcard() {
  const cardInner = document.getElementById('flashcard-inner');
  const jumpInput = document.getElementById('fc-jump-input');
  const totalCount = document.getElementById('fc-total-count');
  if (cardInner) {
    cardInner.classList.remove('is-flipped');
    state.isCardFlipped = false;
  }

  const rateButtons = document.querySelectorAll('#pane-flashcards .btn-rate-forgot, #pane-flashcards .btn-rate-vhard, #pane-flashcards .btn-rate-hard, #pane-flashcards .btn-rate-good, #pane-flashcards .btn-rate-easy');

  if (!state.words || state.words.length === 0) {
    rateButtons.forEach(b => { b.disabled = true; b.classList.add('opacity-40', 'cursor-not-allowed'); });
    const frontWord = document.getElementById('fc-front-word');
    if (frontWord) frontWord.textContent = 'Kho từ đang trống';
    const frontIpa = document.getElementById('fc-front-ipa');
    if (frontIpa) frontIpa.textContent = 'Hãy tải lên file PDF/Word hoặc thêm từ mới';
    const frontPos = document.getElementById('fc-front-pos');
    if (frontPos) frontPos.textContent = '--';
    const frontLevel = document.getElementById('fc-front-level');
    if (frontLevel) frontLevel.textContent = '--';

    const backWord = document.getElementById('fc-back-word');
    if (backWord) backWord.textContent = 'Kho từ đang trống';
    const backMeaning = document.getElementById('fc-back-meaning');
    if (backMeaning) backMeaning.textContent = 'Chưa có từ vựng nào được lưu';
    const backExample = document.getElementById('fc-back-example');
    if (backExample) backExample.textContent = 'Hãy tải lên tài liệu PDF hoặc Word để hệ thống tự động trích xuất từ vựng và câu ví dụ cho bạn.';
    const backExampleBox = document.getElementById('fc-back-example-box');
    if (backExampleBox) backExampleBox.classList.remove('hidden');
    const backExamNote = document.getElementById('fc-back-exam-note');
    if (backExamNote) { backExamNote.textContent = ''; backExamNote.classList.add('hidden'); }
    const backExamMeta = document.getElementById('fc-back-exam-meta');
    if (backExamMeta) { backExamMeta.innerHTML = ''; backExamMeta.classList.add('hidden'); }

    if (jumpInput) { jumpInput.value = 0; jumpInput.max = 0; }
    if (totalCount) totalCount.textContent = '/ 0';
    return;
  }

  rateButtons.forEach(b => { b.disabled = false; b.classList.remove('opacity-40', 'cursor-not-allowed'); });

  if (state.currentCardIndex >= state.words.length) state.currentCardIndex = 0;
  if (state.currentCardIndex < 0) state.currentCardIndex = state.words.length - 1;

  const w = state.words[state.currentCardIndex];
  const fcWord = decodeHtmlEntities(w.word || '');
  const fcIpa = decodeHtmlEntities(w.ipa || '') || `/${fcWord}/`;
  const fcPos = decodeHtmlEntities(w.pos || 'vocabulary');
  const fcLevel = decodeHtmlEntities(w.cefr_level || 'B1');

  // Populate Front
  document.getElementById('fc-front-word').textContent = fcWord;
  document.getElementById('fc-front-ipa').textContent = fcIpa;
  document.getElementById('fc-front-pos').textContent = fcPos;
  document.getElementById('fc-front-level').textContent = fcLevel;
  
  if (jumpInput) {
    jumpInput.value = state.currentCardIndex + 1;
    jumpInput.max = state.words.length;
  }
  if (totalCount) {
    totalCount.textContent = `/ ${state.words.length}`;
  }

  // Populate Back
  document.getElementById('fc-back-word').textContent = fcWord;
  document.getElementById('fc-back-meaning').textContent = cleanVietnamese(w.meaning_vi);
  const rawEx = (w.example_sentence || '').trim();
  const rawNote = (w.exam_note || '').trim();
  const backExampleBox = document.getElementById('fc-back-example-box');
  const backExamNote = document.getElementById('fc-back-exam-note');
  if (!rawEx && rawNote) {
    if (backExampleBox) backExampleBox.classList.add('hidden');
    if (backExamNote) {
      backExamNote.textContent = rawNote;
      backExamNote.classList.remove('hidden');
    }
  } else {
    if (backExampleBox) backExampleBox.classList.remove('hidden');
    if (backExamNote) { backExamNote.textContent = ''; backExamNote.classList.add('hidden'); }
    const cleanSentence = formatCleanSentence(w.example_sentence, fcWord);
    document.getElementById('fc-back-example').textContent = cleanSentence ? `"${cleanSentence}"` : `Example for ${fcWord}`;
  }

  const backExamMeta = document.getElementById('fc-back-exam-meta');
  if (backExamMeta) {
    const syns = Array.isArray(w.synonyms) ? w.synonyms.slice(0, 5) : [];
    const ants = Array.isArray(w.antonyms) ? w.antonyms.slice(0, 5) : [];
    const refs = Array.isArray(w.exam_refs) ? w.exam_refs : [];
    const crossCount = Number(w.cross_exam_count) || 1;
    const parts = [];

    if (syns.length > 0) {
      const pills = syns.map(s =>
        `<button type="button" data-word="${escapeHtml(s)}" onclick="event.stopPropagation(); speakText(this.getAttribute('data-word'))" class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-emerald-500/20 hover:bg-emerald-500/35 text-emerald-200 border border-emerald-400/30 transition cursor-pointer">${escapeHtml(s)}</button>`
      ).join('');
      parts.push(`<div class="flex flex-wrap items-center gap-1"><span class="text-[10px] uppercase tracking-wider text-emerald-300/80 font-bold mr-1">Đồng nghĩa:</span>${pills}</div>`);
    }
    if (ants.length > 0) {
      const pills = ants.map(a =>
        `<button type="button" data-word="${escapeHtml(a)}" onclick="event.stopPropagation(); speakText(this.getAttribute('data-word'))" class="px-2 py-0.5 rounded-full text-[11px] font-semibold bg-rose-500/20 hover:bg-rose-500/35 text-rose-200 border border-rose-400/30 transition cursor-pointer">${escapeHtml(a)}</button>`
      ).join('');
      parts.push(`<div class="flex flex-wrap items-center gap-1"><span class="text-[10px] uppercase tracking-wider text-rose-300/80 font-bold mr-1">Trái nghĩa:</span>${pills}</div>`);
    }

    const badges = [];
    refs.forEach(r => {
      if (!r || !r.deck) return;
      const pieces = [r.deck_label || r.deck];
      if (r.section_label) pieces.push(r.section_label);
      else if (r.section) pieces.push(r.section);
      if (Array.isArray(r.questions) && r.questions.length > 0) pieces.push(r.questions.join(', '));
      badges.push(`<span class="px-2 py-0.5 rounded-md text-[11px] font-semibold bg-indigo-500/25 text-indigo-200 border border-indigo-400/30">${escapeHtml(pieces.join(' · '))}</span>`);
    });
    if (crossCount > 1) {
      badges.push(`<span class="px-2 py-0.5 rounded-md text-[11px] font-bold bg-amber-500/25 text-amber-200 border border-amber-400/30">🔥 ${crossCount} bộ</span>`);
    }
    if (badges.length > 0) {
      parts.push(`<div class="flex flex-wrap items-center gap-1.5 pt-0.5">${badges.join('')}</div>`);
    }

    if (parts.length > 0) {
      backExamMeta.innerHTML = parts.join('');
      backExamMeta.classList.remove('hidden');
    } else {
      backExamMeta.innerHTML = '';
      backExamMeta.classList.add('hidden');
    }
  }

  // Dynamic SM-2 interval previews on Flashcard rating buttons
  for (let q = 1; q <= 5; q++) {
    const fcIntEl = document.getElementById(`fc-interval-${q}`);
    if (fcIntEl) fcIntEl.textContent = previewSm2Interval(w, q, 'flashcard');
  }
}

function jumpToCard(val) {
  if (!state.words || state.words.length === 0) return;
  const num = parseInt(val);
  if (isNaN(num)) return;
  state.currentCardIndex = Math.max(0, Math.min(num - 1, state.words.length - 1));
  renderFlashcard();
}

function flipCurrentCard() {
  if (!state.words || state.words.length === 0) {
    showToast('Kho từ đang trống. Hãy tải tài liệu hoặc thêm từ để bắt đầu học!');
    return;
  }
  const cardInner = document.getElementById('flashcard-inner');
  if (!cardInner) return;
  state.isCardFlipped = !state.isCardFlipped;
  cardInner.classList.toggle('is-flipped', state.isCardFlipped);
}

function nextCard() {
  if (!state.words || state.words.length === 0) return;
  state.currentCardIndex = (state.currentCardIndex + 1) % state.words.length;
  renderFlashcard();
}

function prevCard() {
  if (!state.words || state.words.length === 0) return;
  state.currentCardIndex = (state.currentCardIndex - 1 + state.words.length) % state.words.length;
  renderFlashcard();
}

function shuffleWords() {
  if (!state.words || state.words.length < 2) return;
  for (let i = state.words.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    [state.words[i], state.words[j]] = [state.words[j], state.words[i]];
  }
  state.currentCardIndex = 0;
  renderFlashcard();
  showToast('Đã xáo trộn danh sách từ vựng ngẫu nhiên');
}

function speakWord() {
  if (!state.words || state.words.length === 0) return;
  const w = state.words[state.currentCardIndex];
  if (w) speakText(w.word);
}

async function rateCard(quality) {
  if (state.isCardSubmitting) return;
  if (!state.words || state.words.length === 0) {
    showToast('Kho từ đang trống, không có từ để đánh giá.');
    return;
  }
  const current = state.words[state.currentCardIndex];
  if (!current) return;

  state.isCardSubmitting = true;
  try {
    const res = await authFetch('/api/words/review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word_id: current.id, quality, mode: 'flashcard' })
    });
    if (res.ok) {
      const resData = await res.json();
      if (resData && resData.word) {
        Object.assign(current, resData.word);
      }
      loadStats();
      showToast(`Đã ghi nhận đánh giá cho "${current.word}"`);
      nextCard();
    }
  } catch (err) {
    console.error('Error submitting card review:', err);
  } finally {
    state.isCardSubmitting = false;
  }
}

// ==========================================
// 2. SPACED REPETITION (SM-2) SESSION MODE
// ==========================================
let srsAbortCtrl = null;

async function initSrsSession() {
  window.VocabUI?.syncSrsModeTabs?.(getSrsMode());
  if (typeof srsTypingTimeout !== 'undefined' && srsTypingTimeout) {
    clearTimeout(srsTypingTimeout);
    srsTypingTimeout = null;
  }
  if (srsAbortCtrl) {
    srsAbortCtrl.abort();
  }
  const fsrsFeedbackEl = document.getElementById('srs-fsrs-feedback');
  if (fsrsFeedbackEl) {
    fsrsFeedbackEl.classList.add('hidden');
    fsrsFeedbackEl.textContent = '';
  }
  srsAbortCtrl = new AbortController();
  const signal = srsAbortCtrl.signal;

  try {
    const res = await authFetch(buildFilteredApiUrl('/api/words/due'), { signal });
    if (!res.ok) return;
    const data = await res.json();
    state.dueWords = data.words || [];
    state.srsIndex = 0;
    state.srsReviewedCount = 0;
    renderSrsCard();
  } catch (err) {
    if (err.name === 'AbortError') return;
    console.error('Error initializing SRS session:', err);
  }
}

function renderSrsCard() {
  window.VocabUI?.syncSrsModeTabs?.(getSrsMode());
  if (typeof srsTypingTimeout !== 'undefined' && srsTypingTimeout) {
    clearTimeout(srsTypingTimeout);
    srsTypingTimeout = null;
  }
  const emptyState = document.getElementById('srs-empty-state');
  const content = document.getElementById('srs-content');
  const queueCounter = document.getElementById('srs-queue-counter');
  const iconBox = document.getElementById('srs-empty-icon-box');
  const title = document.getElementById('srs-empty-title');
  const desc = document.getElementById('srs-empty-desc');
  const btn = document.getElementById('srs-empty-btn');

  // Trường hợp 1: Kho từ vựng hoàn toàn trống (0 từ)
  if (!state.words || state.words.length === 0) {
    emptyState.classList.remove('hidden');
    content.classList.add('hidden');
    queueCounter.textContent = '0 từ trong kho';
    if (iconBox) {
      iconBox.className = 'w-16 h-16 bg-indigo-50 text-indigo-600 rounded-full flex items-center justify-center mx-auto';
      iconBox.innerHTML = '<i data-lucide="folder-open" class="w-8 h-8"></i>';
    }
    if (title) title.textContent = 'Kho từ vựng hiện đang trống';
    if (desc) desc.textContent = 'Bạn chưa có từ vựng nào trong kho. Hãy bấm nút bên dưới để tải lên tài liệu PDF/Word nhé!';
    if (btn) {
      const btnText = btn.querySelector('.uiv-btn-text');
      if (btnText) btnText.textContent = 'Tải tài liệu lên ngay';
      else btn.textContent = 'Tải tài liệu lên ngay';
      btn.onclick = () => openUploadModal();
    }
    refreshIcons(emptyState);
    return;
  }

  // Trường hợp 2: Đã có từ nhưng không còn từ nào đến hạn ôn hôm nay
  if (state.dueWords.length === 0 || state.srsIndex >= state.dueWords.length) {
    emptyState.classList.remove('hidden');
    content.classList.add('hidden');
    queueCounter.textContent = '0 từ đến hạn';
    if (iconBox) {
      iconBox.className = 'w-16 h-16 bg-emerald-50 text-emerald-600 rounded-full flex items-center justify-center mx-auto';
      iconBox.innerHTML = '<i data-lucide="check-check" class="w-8 h-8"></i>';
    }
    if (title) title.textContent = 'Hoàn thành phiên ôn tập hôm nay!';
    if (desc) desc.textContent = 'Bạn đã ôn tập xong tất cả từ vựng cần ôn theo lịch SM-2 hôm nay. Tuyệt vời!';
    if (btn) {
      const btnText = btn.querySelector('.uiv-btn-text');
      if (btnText) btnText.textContent = 'Tiếp tục học với Flashcards';
      else btn.textContent = 'Tiếp tục học với Flashcards';
      btn.onclick = () => switchTab('flashcards');
    }
    refreshIcons(emptyState);
    if (state.srsReviewedCount > 0) {
      triggerConfetti();
      state.srsReviewedCount = 0;
    }
    return;
  }

  emptyState.classList.add('hidden');
  content.classList.remove('hidden');
  queueCounter.textContent = `Còn ${state.dueWords.length - state.srsIndex} từ cần ôn`;

  const w = state.dueWords[state.srsIndex];
  state.isSrsRevealed = false;

  // Display repetition count and review interval telemetry
  const repEl = document.getElementById('srs-rep-count');
  const intvEl = document.getElementById('srs-cur-interval');
  const efEl = document.getElementById('srs-cur-ef');
  if (repEl) repEl.textContent = w.repetitions || 0;
  if (intvEl) intvEl.textContent = w.interval || 1;
  if (efEl) efEl.textContent = (w.ease_factor || 2.5).toFixed(2);

  // Subtle FSRS cognitive metrics (stability, difficulty, is_leech) when provided
  const fsrsMetricsEl = document.getElementById('srs-fsrs-metrics');
  const fsrsStabEl = document.getElementById('srs-fsrs-stability');
  const fsrsDiffEl = document.getElementById('srs-fsrs-difficulty');
  const leechBadgeEl = document.getElementById('srs-leech-badge');
  const hasStability = typeof w.stability === 'number' && !Number.isNaN(w.stability);
  const hasDifficulty = typeof w.difficulty === 'number' && !Number.isNaN(w.difficulty);
  if (fsrsMetricsEl) {
    if (hasStability || hasDifficulty) {
      if (fsrsStabEl) fsrsStabEl.textContent = (hasStability ? w.stability : 0).toFixed(1);
      if (fsrsDiffEl) fsrsDiffEl.textContent = (hasDifficulty ? w.difficulty : 5).toFixed(1);
      fsrsMetricsEl.classList.remove('hidden');
    } else {
      fsrsMetricsEl.classList.add('hidden');
    }
  }
  if (leechBadgeEl) {
    const isLeech = Boolean(w.is_leech) || (Number(w.lapses) || 0) >= 8;
    leechBadgeEl.classList.toggle('hidden', !isLeech);
  }

  // Dynamic calculated interval previews based on SM-2
  for (let q = 1; q <= 5; q++) {
    const intEl = document.getElementById(`srs-interval-${q}`);
    if (intEl) intEl.textContent = previewSm2Interval(w, q, 'srs');
  }

  const mode = (typeof getSrsMode === 'function') ? getSrsMode() : 'flashcard';
  const wordEl = document.getElementById('srs-word');
  const ipaEl = document.getElementById('srs-ipa');
  const meaningEl = document.getElementById('srs-meaning');
  const exampleEl = document.getElementById('srs-example');
  
  const typingZone = document.getElementById('srs-typing-zone');
  const typingInput = document.getElementById('srs-typing-input');
  const answerBox = document.getElementById('srs-answer-box');
  const ratingBox = document.getElementById('srs-rating-buttons');
  const showBtnWrapper = document.getElementById('srs-show-answer-btn-wrapper');
  const clozeHint = document.getElementById('srs-cloze-hint');
  const clozePrompt = document.getElementById('srs-cloze-prompt');
  const clozeSentenceEl = document.getElementById('srs-cloze-sentence');
  const clozeMeaningEl = document.getElementById('srs-cloze-meaning');
  
  // Reset display states
  if (exampleEl) exampleEl.classList.remove('hidden');
  if (typingZone) typingZone.classList.add('hidden');
  if (answerBox) answerBox.classList.add('hidden');
  if (ratingBox) ratingBox.classList.add('hidden');
  if (showBtnWrapper) showBtnWrapper.classList.add('hidden');
  if (clozeHint) clozeHint.classList.add('hidden');
  if (clozePrompt) clozePrompt.classList.add('hidden');
  if (clozeSentenceEl) clozeSentenceEl.textContent = '';
  if (clozeMeaningEl) clozeMeaningEl.textContent = '';
  if (typingInput) {
    typingInput.value = '';
    typingInput.classList.remove('border-rose-500', 'bg-rose-50', 'border-emerald-500', 'bg-emerald-50');
  }
  
  let srsSentence = '';
  const srsWordText = decodeHtmlEntities(w.word || '');
  const srsIpaText = decodeHtmlEntities(w.ipa || '') || `/${srsWordText}/`;
  if (mode === 'flashcard') {
    wordEl.textContent = srsWordText;
    ipaEl.textContent = srsIpaText;
    meaningEl.textContent = cleanVietnamese(w.meaning_vi);
    srsSentence = formatCleanSentence(w.example_sentence, srsWordText);
    if(exampleEl) exampleEl.textContent = srsSentence ? `"${srsSentence}"` : '';
    showBtnWrapper.classList.remove('hidden');
  } else if (mode === 'cloze') {
    const cleanMeaning = cleanVietnamese(w.meaning_vi);
    wordEl.textContent = '...';
    ipaEl.textContent = '';
    meaningEl.textContent = cleanMeaning;
    
    srsSentence = w.example_sentence ? decodeHtmlEntities(w.example_sentence).replace(/\|/g, ' - ') : '';
    if (srsSentence && srsSentence !== 'Trong bài đọc') {
        const regex = new RegExp(`\\b${escapeRegex(srsWordText)}\\b`, 'i');
        srsSentence = srsSentence.replace(regex, '[...]');
    } else {
        srsSentence = 'Không có câu ví dụ cho từ này.';
    }
    if(exampleEl) exampleEl.textContent = srsSentence ? `"${srsSentence}"` : '';
    if (clozeSentenceEl) clozeSentenceEl.textContent = srsSentence ? `"${srsSentence}"` : '';
    if (clozeMeaningEl) clozeMeaningEl.textContent = cleanMeaning ? `Nghĩa gợi ý: ${cleanMeaning}` : '';
    if (clozePrompt) clozePrompt.classList.remove('hidden');
    
    typingZone.classList.remove('hidden');
    clozeHint.textContent = 'Điền từ còn thiếu vào chỗ trống:';
    clozeHint.classList.remove('hidden');
    setTimeout(() => typingInput && typingInput.focus(), 100);
  } else if (mode === 'spelling') {
    wordEl.textContent = '?';
    ipaEl.textContent = 'Nghe và gõ lại từ';
    meaningEl.textContent = cleanVietnamese(w.meaning_vi);
    if(exampleEl) exampleEl.classList.add('hidden');
    
    typingZone.classList.remove('hidden');
    clozeHint.textContent = 'Lắng nghe phát âm và gõ từ:';
    clozeHint.classList.remove('hidden');
    
    speakText(srsWordText);
    setTimeout(() => typingInput && typingInput.focus(), 100);
  }
}

function revealSrsAnswer() {
  state.isSrsRevealed = true;
  const answerBox = document.getElementById('srs-answer-box');
  const ratingBox = document.getElementById('srs-rating-buttons');
  const showBtnWrapper = document.getElementById('srs-show-answer-btn-wrapper');
  if (answerBox) answerBox.classList.remove('hidden');
  if (ratingBox) ratingBox.classList.remove('hidden');
  if (showBtnWrapper) showBtnWrapper.classList.add('hidden');
  speakSrsWord();
}

function speakSrsWord() {
  const w = state.dueWords[state.srsIndex];
  if (w) speakText(w.word);
}

let isSrsSubmitting = false;

async function submitSrsReview(quality) {
  if (isSrsSubmitting) return;
  if (typeof srsTypingTimeout !== 'undefined' && srsTypingTimeout) {
    clearTimeout(srsTypingTimeout);
    srsTypingTimeout = null;
  }
  const w = (state.dueWords || [])[state.srsIndex];
  if (!w) return;

  isSrsSubmitting = true;
  try {
    const res = await authFetch('/api/words/review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word_id: w.id, quality, mode: 'srs' })
    });
    if (res.ok) {
      const resData = await res.json();
      if (resData && resData.word) {
        Object.assign(w, resData.word);
        const mainWord = (state.words || []).find(item => item.id === w.id);
        if (mainWord) {
          Object.assign(mainWord, resData.word);
        }
        const rw = resData.word;
        const fsrsFeedbackEl = document.getElementById('srs-fsrs-feedback');
        if (fsrsFeedbackEl && (typeof rw.stability === 'number' || typeof rw.difficulty === 'number' || rw.is_leech)) {
          const parts = [];
          if (typeof rw.stability === 'number') parts.push(`Ổn định (S): ${rw.stability.toFixed(1)} ngày`);
          if (typeof rw.difficulty === 'number') parts.push(`Độ khó (D): ${rw.difficulty.toFixed(1)}`);
          if (rw.is_leech) parts.push('⚠️ Leech (cần ôn kỹ)');
          fsrsFeedbackEl.textContent = `FSRS vừa cập nhật (${decodeHtmlEntities(w.word || '')}): ${parts.join(' • ')}`;
          fsrsFeedbackEl.classList.remove('hidden');
        }
      }
      loadStats();
      state.srsReviewedCount = (state.srsReviewedCount || 0) + 1;
      state.srsIndex++;
      renderSrsCard();
    }
  } catch (err) {
    console.error('Error submitting SRS review:', err);
  } finally {
    isSrsSubmitting = false;
  }
}

// ==========================================
// 3. MULTIPLE CHOICE QUIZ & TRAP QUIZ MODE
// ==========================================
state.quizMode = 'normal';
state.trapSession = {
  questions: [],
  index: 0,
  score: 0,
  reversals: 0,
  wrongWords: [],
  startedAt: 0,
  answered: false,
};

function setQuizMode(mode) {
  const allowed = ['normal', 'closest', 'opposite', 'mixed'];
  state.quizMode = allowed.includes(mode) ? mode : 'normal';
  const activeCls = ['bg-white', 'dark:bg-zinc-800', 'text-indigo-600', 'dark:text-indigo-400', 'shadow-sm'];
  const idleCls = ['text-slate-500', 'dark:text-zinc-400'];

  allowed.forEach(m => {
    const btn = document.getElementById(`quiz-mode-${m}`);
    if (!btn) return;
    if (m === state.quizMode) {
      btn.classList.add(...activeCls);
      btn.classList.remove(...idleCls);
    } else {
      btn.classList.remove(...activeCls);
      btn.classList.add(...idleCls);
    }
  });

  initQuiz();
}

function initQuiz() {
  const normalBox = document.getElementById('quiz-question-box');
  const trapBox = document.getElementById('trap-quiz-box');
  const trapProgress = document.getElementById('trap-quiz-progress');

  if (state.quizMode && state.quizMode !== 'normal') {
    if (normalBox) normalBox.classList.add('hidden');
    if (trapBox) trapBox.classList.remove('hidden');
    if (trapProgress) trapProgress.classList.remove('hidden');
    startTrapQuizSession(state.quizMode);
    return;
  }

  if (normalBox) normalBox.classList.remove('hidden');
  if (trapBox) trapBox.classList.add('hidden');
  if (trapProgress) trapProgress.classList.add('hidden');

  state.quizScore = 0;
  state.quizStreak = 0;
  document.getElementById('quiz-score').textContent = 'Điểm: 0';
  document.getElementById('quiz-streak').textContent = 'Chuỗi: 0 🔥';
  nextQuizQuestion();
}

async function startTrapQuizSession(mode) {
  const cardEl = document.getElementById('trap-quiz-card');
  const summaryEl = document.getElementById('trap-quiz-summary');
  const instrEl = document.getElementById('trap-quiz-instruction');
  const badgeEl = document.getElementById('trap-quiz-real-badge');
  const stemEl = document.getElementById('trap-quiz-stem');
  const optsEl = document.getElementById('trap-quiz-options');
  const fbEl = document.getElementById('trap-quiz-feedback');
  const nextBtn = document.getElementById('trap-quiz-next-btn');
  const progressEl = document.getElementById('trap-quiz-progress');

  if (summaryEl) summaryEl.classList.add('hidden');
  if (cardEl) cardEl.classList.remove('hidden');
  if (instrEl) instrEl.textContent = '';
  if (badgeEl) { badgeEl.textContent = ''; badgeEl.classList.add('hidden'); }
  if (fbEl) fbEl.classList.add('hidden');
  if (nextBtn) nextBtn.classList.add('hidden');
  if (stemEl) stemEl.textContent = 'Đang tạo bộ câu hỏi CLOSEST / OPPOSITE...';
  if (optsEl) optsEl.innerHTML = '';

  state.quizScore = 0;
  state.quizStreak = 0;
  document.getElementById('quiz-score').textContent = 'Điểm: 0';
  document.getElementById('quiz-streak').textContent = 'Chuỗi: 0 🔥';

  const { signal, seq } = beginAsyncFlow('trapQuiz');
  try {
    const baseUrl = `/api/quiz/trap?mode=${encodeURIComponent(mode)}&count=10`;
    const res = await authFetch(buildFilteredApiUrl(baseUrl), { signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!isFlowCurrent('trapQuiz', seq)) return;
    const questions = Array.isArray(data.questions) ? data.questions : [];

    state.trapSession = {
      questions,
      index: 0,
      score: 0,
      reversals: 0,
      wrongWords: [],
      startedAt: Date.now(),
      answered: false,
    };

    if (questions.length === 0) {
      if (progressEl) progressEl.textContent = '0/0';
      if (stemEl) {
        const msg = data.reason === 'not_enough_words'
          ? 'Cần ít nhất 4 từ vựng có đồng/trái nghĩa trong bộ lọc hiện tại để mở Trap Quiz.'
          : 'Không đủ từ có dữ liệu đồng/trái nghĩa cho chế độ này.';
        stemEl.textContent = msg;
      }
      if (optsEl) optsEl.innerHTML = '';
      return;
    }

    renderTrapQuestion();
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    if (!isFlowCurrent('trapQuiz', seq)) return;
    console.error('Error loading trap quiz:', err);
    if (stemEl) stemEl.textContent = 'Không thể tải câu hỏi Trap Quiz. Vui lòng thử lại.';
  }
}

function renderTrapQuestion() {
  const sess = state.trapSession;
  const cardEl = document.getElementById('trap-quiz-card');
  const summaryEl = document.getElementById('trap-quiz-summary');
  const instrEl = document.getElementById('trap-quiz-instruction');
  const badgeEl = document.getElementById('trap-quiz-real-badge');
  const stemEl = document.getElementById('trap-quiz-stem');
  const optsEl = document.getElementById('trap-quiz-options');
  const fbEl = document.getElementById('trap-quiz-feedback');
  const nextBtn = document.getElementById('trap-quiz-next-btn');
  const progressEl = document.getElementById('trap-quiz-progress');

  if (!sess || sess.index >= sess.questions.length) {
    renderTrapSummary();
    return;
  }

  const q = sess.questions[sess.index];
  sess.startedAt = Date.now();
  sess.answered = false;

  if (summaryEl) summaryEl.classList.add('hidden');
  if (cardEl) cardEl.classList.remove('hidden');
  if (fbEl) { fbEl.classList.add('hidden'); fbEl.innerHTML = ''; }
  if (nextBtn) nextBtn.classList.add('hidden');
  if (progressEl) progressEl.textContent = `Câu ${sess.index + 1}/${sess.questions.length}`;

  const kindWord = q.mode === 'opposite' ? 'OPPOSITE' : 'CLOSEST';
  if (instrEl) {
    instrEl.textContent = `Mark the letter A, B, C, or D to indicate the word(s) ${kindWord} in meaning to the bold word(s) in each of the following questions.`;
  }

  if (badgeEl) {
    if (q.is_real_exam && q.exam_label) {
      badgeEl.textContent = `📌 ${q.exam_label}`;
      badgeEl.classList.remove('hidden');
    } else {
      badgeEl.textContent = '';
      badgeEl.classList.add('hidden');
    }
  }

  if (stemEl) {
    if (q.stem_html) {
      stemEl.innerHTML = q.stem_html;
    } else {
      const posBadge = q.pos ? ` <span class="text-xs font-semibold text-indigo-500">(${escapeHtml(q.pos)})</span>` : '';
      stemEl.innerHTML = `<strong class="text-2xl font-black text-indigo-900 dark:text-indigo-200">${escapeHtml(q.word || '')}</strong>${posBadge}`;
    }
  }

  if (optsEl) {
    optsEl.innerHTML = '';
    const letters = ['A', 'B', 'C', 'D'];
    (q.options || []).forEach((optText, idx) => {
      const btn = document.createElement('button');
      btn.type = 'button';
      btn.className = 'trap-opt-btn uiv-glass-card w-full p-4 text-left border-2 border-slate-200 dark:border-zinc-800 hover:border-indigo-500 dark:hover:border-indigo-500 rounded-2xl font-medium text-slate-800 dark:text-zinc-100 transition flex items-center gap-3 bg-white dark:bg-zinc-900 cursor-pointer';
      btn.innerHTML = `<span class="font-black text-indigo-600 dark:text-indigo-400">${letters[idx]}.</span><span class="trap-opt-text">${escapeHtml(optText)}</span>`;
      btn.onclick = () => selectTrapAnswer(idx, btn);
      optsEl.appendChild(btn);
    });
  }
}

async function selectTrapAnswer(chosenIdx, selectedBtn) {
  const sess = state.trapSession;
  if (!sess || sess.answered) return;
  const q = sess.questions[sess.index];
  if (!q) return;

  sess.answered = true;
  const elapsedMs = Math.max(0, Date.now() - (sess.startedAt || Date.now()));
  const buttons = document.querySelectorAll('.trap-opt-btn');

  buttons.forEach((btn, idx) => {
    btn.disabled = true;
    if (idx === q.answer_index) {
      btn.classList.remove('border-slate-200', 'dark:border-zinc-800');
      btn.classList.add('border-emerald-500', 'bg-emerald-50', 'dark:bg-emerald-950/50', 'text-emerald-800', 'dark:text-emerald-200', 'font-bold');
    }
  });

  const isCorrect = chosenIdx === q.answer_index;
  const isReversal = !isCorrect && q.trap_index >= 0 && chosenIdx === q.trap_index && !(q.explain && q.explain.trap_unavailable);

  if (isCorrect) {
    sess.score += 1;
    state.quizScore += 10;
    state.quizStreak += 1;
    window.VocabUI?.triggerCelebrateBurst?.('#quiz-streak');
  } else {
    selectedBtn.classList.remove('border-slate-200', 'dark:border-zinc-800');
    selectedBtn.classList.add('border-rose-500', 'bg-rose-50', 'dark:bg-rose-950/50', 'text-rose-800', 'dark:text-rose-200');
    state.quizStreak = 0;
    if (isReversal) {
      sess.reversals += 1;
      const chosenWord = (q.options || [])[chosenIdx] || '';
      const relLabel = q.mode === 'closest' ? 'TRÁI' : 'ĐỒNG';
      showToast(`⚠️ Bẫy đảo chiều: "${chosenWord}" là ${relLabel} nghĩa của "${q.word}". Đề hỏi ${q.mode.toUpperCase()}.`);
    }
    if (!sess.wrongWords.some(item => item.word_id === q.word_id)) {
      sess.wrongWords.push({
        word_id: q.word_id,
        word: q.word,
        meaning_vi: (q.explain && q.explain.meaning_vi) || '',
        is_reversal: isReversal,
      });
    }
  }

  document.getElementById('quiz-score').textContent = `Điểm: ${state.quizScore}`;
  document.getElementById('quiz-streak').textContent = `Chuỗi: ${state.quizStreak} 🔥`;

  const fbEl = document.getElementById('trap-quiz-feedback');
  if (fbEl) {
    const syns = Array.isArray(q.explain?.synonyms) ? q.explain.synonyms : [];
    const ants = Array.isArray(q.explain?.antonyms) ? q.explain.antonyms : [];
    const meaningVi = q.explain?.meaning_vi || '';

    const renderSpeakPills = (list, cls) => list.map(t =>
      `<button type="button" data-word="${escapeHtml(t)}" onclick="speakText(this.getAttribute('data-word'))" class="inline-flex items-center gap-1 px-2.5 py-1 rounded-full text-xs font-semibold ${cls} transition cursor-pointer">${escapeHtml(t)} <span aria-hidden="true">🔊</span></button>`
    ).join('');

    const headerHtml = isCorrect
      ? `<div class="font-bold text-emerald-700 dark:text-emerald-300">✅ Chính xác! ${escapeHtml(q.word)}${meaningVi ? ` — ${escapeHtml(meaningVi)}` : ''}</div>`
      : isReversal
        ? `<div class="font-bold text-amber-700 dark:text-amber-300">⚠️ Dính bẫy đảo chiều! Đáp án đúng là <strong>${escapeHtml((q.options || [])[q.answer_index] || '')}</strong>.${meaningVi ? ` (${escapeHtml(q.word)}: ${escapeHtml(meaningVi)})` : ''}</div>`
        : `<div class="font-bold text-rose-700 dark:text-rose-300">❌ Chưa chính xác! Đáp án đúng là <strong>${escapeHtml((q.options || [])[q.answer_index] || '')}</strong>.${meaningVi ? ` (${escapeHtml(q.word)}: ${escapeHtml(meaningVi)})` : ''}</div>`;

    const synRow = syns.length
      ? `<div class="flex flex-wrap items-center gap-1.5"><span class="text-xs font-bold text-emerald-700 dark:text-emerald-300 mr-1">Synonyms:</span>${renderSpeakPills(syns, 'bg-emerald-100 dark:bg-emerald-950/60 text-emerald-800 dark:text-emerald-200 hover:bg-emerald-200')}</div>`
      : '';
    const antRow = ants.length
      ? `<div class="flex flex-wrap items-center gap-1.5"><span class="text-xs font-bold text-rose-700 dark:text-rose-300 mr-1">Antonyms:</span>${renderSpeakPills(ants, 'bg-rose-100 dark:bg-rose-950/60 text-rose-800 dark:text-rose-200 hover:bg-rose-200')}</div>`
      : '';

    fbEl.className = `p-4 rounded-2xl text-sm space-y-2.5 border ${isCorrect ? 'bg-emerald-50/80 dark:bg-emerald-950/30 border-emerald-200 dark:border-emerald-800' : 'bg-rose-50/80 dark:bg-rose-950/30 border-rose-200 dark:border-rose-800'}`;
    fbEl.innerHTML = headerHtml + synRow + antRow;
    fbEl.classList.remove('hidden');
  }

  const nextBtn = document.getElementById('trap-quiz-next-btn');
  if (nextBtn) {
    nextBtn.textContent = (sess.index + 1 >= sess.questions.length) ? 'Xem tổng kết' : 'Câu tiếp theo';
    nextBtn.classList.remove('hidden');
  }

  if (q.word_id) {
    try {
      await authFetch('/api/quiz/trap/answer', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          word_id: q.word_id,
          mode: q.mode,
          chosen_index: chosenIdx,
          answer_index: q.answer_index,
          trap_index: q.trap_index,
          ms: elapsedMs,
        }),
      });
      loadStats();
      loadExamDeckTree();
    } catch (err) {
      console.warn('Trap quiz answer submission failed:', err);
    }
  }
}

function nextTrapQuizQuestion() {
  if (!state.trapSession) return;
  state.trapSession.index += 1;
  renderTrapQuestion();
}

function openWordInFlashcard(wordId) {
  const numId = Number(wordId);
  const idx = (state.words || []).findIndex(w => Number(w.id) === numId);
  if (idx >= 0) {
    state.currentCardIndex = idx;
    switchTab('flashcards');
    return;
  }
  // If filtered out, clear filter and jump
  state.examFilter = { deck: '', section: '', group: '', crossOnly: false };
  saveExamFilter(state.examFilter);
  renderExamFilterBar();
  loadWords().then(() => {
    const newIdx = (state.words || []).findIndex(w => Number(w.id) === numId);
    state.currentCardIndex = newIdx >= 0 ? newIdx : 0;
    switchTab('flashcards');
  });
}

function renderTrapSummary() {
  const sess = state.trapSession;
  const cardEl = document.getElementById('trap-quiz-card');
  const summaryEl = document.getElementById('trap-quiz-summary');
  if (!sess || !summaryEl) return;

  if (cardEl) cardEl.classList.add('hidden');
  const total = sess.questions.length;
  const wrongListHtml = sess.wrongWords.length
    ? `<div class="space-y-2 text-left">
        <p class="text-xs font-bold uppercase tracking-wider text-slate-500 dark:text-zinc-400">Từ cần ôn lại (bấm để mở Flashcard):</p>
        <div class="flex flex-wrap gap-2">${sess.wrongWords.map(w =>
          `<button type="button" data-word-id="${Number(w.word_id) || 0}" onclick="openWordInFlashcard(this.getAttribute('data-word-id'))" class="px-3 py-1.5 rounded-xl text-xs font-bold border transition cursor-pointer ${w.is_reversal ? 'bg-amber-100 dark:bg-amber-950/60 text-amber-800 dark:text-amber-200 border-amber-300 dark:border-amber-700' : 'bg-white dark:bg-zinc-800 text-slate-700 dark:text-zinc-200 border-slate-200 dark:border-zinc-700 hover:border-indigo-500'}">${w.is_reversal ? '⚠️ ' : ''}${escapeHtml(w.word || '')}</button>`
        ).join('')}</div>
      </div>`
    : `<p class="text-sm font-semibold text-emerald-600 dark:text-emerald-400">🎉 Tuyệt vời! Không sai câu nào và không dính bẫy đảo chiều!</p>`;

  summaryEl.innerHTML = `
    <div class="text-center space-y-2">
      <h3 class="text-2xl font-black text-indigo-900 dark:text-indigo-200">Kết quả Trap Quiz</h3>
      <p class="text-lg font-bold text-slate-700 dark:text-zinc-200">Đúng <span class="text-emerald-600 dark:text-emerald-400">${sess.score}/${total}</span> câu · Điểm: <span class="text-indigo-600 dark:text-indigo-400">${state.quizScore}</span></p>
      <p class="text-sm font-semibold ${sess.reversals > 0 ? 'text-amber-600 dark:text-amber-400' : 'text-slate-500 dark:text-zinc-400'}">Số lần dính bẫy đảo chiều: <strong>${sess.reversals}</strong></p>
    </div>
    ${wrongListHtml}
    <div class="flex justify-center pt-2">
      <button type="button" onclick="startTrapQuizSession(state.quizMode)" class="px-6 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-2xl shadow-sm transition cursor-pointer">Chơi lượt mới</button>
    </div>
  `;
  summaryEl.classList.remove('hidden');
  if (sess.score === total && total > 0) triggerConfetti();
}

function nextQuizQuestion() {
  const targetWordEl = document.getElementById('quiz-target-word');
  const contextSentenceEl = document.getElementById('quiz-context-sentence');
  const optionsContainer = document.getElementById('quiz-options');
  const feedback = document.getElementById('quiz-feedback');
  const nextBtn = document.getElementById('quiz-next-btn');

  if (feedback) feedback.classList.add('hidden');
  if (nextBtn) nextBtn.classList.add('hidden');

  if (!state.words || state.words.length < 4) {
    if (targetWordEl) targetWordEl.textContent = 'Chưa đủ từ vựng';
    if (contextSentenceEl) contextSentenceEl.textContent = 'Kho từ cần ít nhất 4 từ vựng để tạo bài trắc nghiệm 4 đáp án.';
    if (optionsContainer) {
      optionsContainer.innerHTML = `
        <div class="col-span-full py-10 text-center space-y-3">
          <p class="text-sm text-slate-400">Bạn có thể nạp ngay bộ từ có sẵn từ Thư viện để bắt đầu chơi.</p>
          <button onclick="openPremadeDecksModal()" class="px-6 py-3 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-2xl shadow-sm transition cursor-pointer">
            Mở thư viện bộ từ mẫu
          </button>
        </div>
      `;
    }
    return;
  }

  // Track session question history so words aren't repeated prematurely
  state.quizHistory = state.quizHistory || [];
  let availableWords = state.words.filter(w => !state.quizHistory.includes(w.id));
  if (availableWords.length === 0) {
    state.quizHistory = [];
    availableWords = state.words;
  }
  const target = availableWords[Math.floor(Math.random() * availableWords.length)];
  state.quizHistory.push(target.id);
  if (state.quizHistory.length > Math.min(10, state.words.length - 1)) {
    state.quizHistory.shift();
  }
  state.currentQuizWord = target;

  const targetWordText = decodeHtmlEntities(target.word || '');
  if (targetWordEl) targetWordEl.textContent = targetWordText;
  const cleanEnglishSentence = formatCleanSentence(target.example_sentence, targetWordText);
  if (contextSentenceEl) {
    if (cleanEnglishSentence) {
      contextSentenceEl.innerHTML = `&ldquo;${highlightWordInSentence(cleanEnglishSentence, targetWordText)}&rdquo;`;
    } else {
      contextSentenceEl.textContent = '';
    }
  }

  // Chuẩn hóa đáp án đúng
  const formattedCorrect = formatQuizChoice(target.meaning_vi);
  let rawChoices = [];
  if (target.distractors && target.distractors.length >= 3) {
    rawChoices = target.distractors.slice(0, 3);
  } else {
    // Lấy nghĩa ngẫu nhiên từ các từ vựng khác
    const others = state.words.filter(w => w.id !== target.id);
    const shuffledOthers = fisherYatesShuffle(others);
    for (let i = 0; i < Math.min(6, shuffledOthers.length); i++) {
      rawChoices.push(shuffledOthers[i].meaning_vi);
    }
  }

  // Chuẩn hóa và lọc trùng 4 lựa chọn
  const choiceSet = new Set([formattedCorrect]);
  const formattedDistractors = [];

  for (const raw of rawChoices) {
    const formatted = formatQuizChoice(raw);
    if (formatted && !choiceSet.has(formatted) && formattedDistractors.length < 3) {
      choiceSet.add(formatted);
      formattedDistractors.push(formatted);
    }
  }

  // Bổ sung thêm nếu chưa đủ 3 phương án gây nhiễu
  if (formattedDistractors.length < 3) {
    const remainingOthers = fisherYatesShuffle(state.words.filter(w => w.id !== target.id));
    for (const other of remainingOthers) {
      const fmtChoice = formatQuizChoice(other.meaning_vi);
      if (fmtChoice && !choiceSet.has(fmtChoice)) {
        choiceSet.add(fmtChoice);
        formattedDistractors.push(fmtChoice);
        if (formattedDistractors.length >= 3) break;
      }
    }
  }

  // Bổ sung từ tách nghĩa phụ của các từ khác nếu vẫn chưa đủ
  if (formattedDistractors.length < 3) {
    for (const other of state.words) {
      if (other.id === target.id) continue;
      const parts = (other.meaning_vi || '').split(/[,;\/\n]/);
      for (const part of parts) {
        const fmt = formatQuizChoice(part);
        if (fmt && fmt.length >= 3 && !choiceSet.has(fmt)) {
          choiceSet.add(fmt);
          formattedDistractors.push(fmt);
          if (formattedDistractors.length >= 3) break;
        }
      }
      if (formattedDistractors.length >= 3) break;
    }
  }

  const richDistractorFallbacks = [
    'Đạt được thành tựu xuất sắc qua nỗ lực bền bỉ',
    'Khả năng thích ứng linh hoạt với hoàn cảnh mới',
    'Tập trung nghiên cứu chuyên sâu về một lĩnh vực',
    'Duy trì sự cân bằng và phát triển ổn định lâu dài',
    'Tạo dựng mối quan hệ tin cậy và hợp tác bền vững',
    'Khám phá quy luật tự nhiên và phân tích logic'
  ];
  for (const fb of richDistractorFallbacks) {
    if (formattedDistractors.length < 3 && !choiceSet.has(fb)) {
      choiceSet.add(fb);
      formattedDistractors.push(fb);
    }
  }

  let finalChoices = [formattedCorrect, ...formattedDistractors];
  // Shuffle choices
  finalChoices = fisherYatesShuffle(finalChoices);

  if (optionsContainer) {
    optionsContainer.innerHTML = '';
  }

  finalChoices.forEach((choice, idx) => {
    const btn = document.createElement('button');
    btn.className = 'quiz-opt-btn uiv-glass-card uiv-tilt-card w-full p-4 text-left border-2 border-slate-200 dark:border-zinc-800 hover:border-indigo-500 dark:hover:border-indigo-500 rounded-2xl font-medium text-slate-800 dark:text-zinc-100 transition flex items-center justify-between group bg-white dark:bg-zinc-900 cursor-pointer';
    btn.innerHTML = `
      <span class="quiz-opt-text">${escapeHtml(choice)}</span>
      <span class="w-6 h-6 rounded-full border border-slate-300 dark:border-zinc-700 flex items-center justify-center text-xs text-slate-400 group-hover:border-indigo-500 group-hover:text-indigo-600 font-bold">${String.fromCharCode(65 + idx)}</span>
    `;
    btn.onclick = () => selectQuizAnswer(btn, choice, formattedCorrect);
    optionsContainer.appendChild(btn);
  });
}

function selectQuizAnswer(selectedBtn, chosenMeaning, correctMeaning) {
  // Disable all options
  document.querySelectorAll('.quiz-opt-btn').forEach(btn => {
    btn.disabled = true;
    const txtSpan = btn.querySelector('.quiz-opt-text');
    const txt = txtSpan ? txtSpan.textContent.trim() : btn.textContent.trim();
    if (txt === correctMeaning) {
      btn.classList.remove('border-slate-200', 'dark:border-zinc-800');
      btn.classList.add('border-emerald-500', 'bg-emerald-50', 'dark:bg-emerald-950/50', 'text-emerald-800', 'dark:text-emerald-200', 'font-bold');
    }
  });

  const feedback = document.getElementById('quiz-feedback');
  feedback.classList.remove('hidden');

  const target = state.currentQuizWord;
  const cleanExp = target ? formatCleanSentence(target.example_sentence, target.word) : '';
  const sentenceExplain = (target && cleanExp) ? `<div class="mt-2 text-xs font-normal opacity-90 p-2.5 rounded-xl bg-white/70 dark:bg-zinc-800/80 border border-slate-200 dark:border-zinc-700 text-slate-700 dark:text-zinc-200">📖 <strong>Câu ví dụ:</strong> ${escapeHtml(cleanExp)}</div>` : '';

  if (chosenMeaning === correctMeaning) {
    selectedBtn.classList.add('border-emerald-500', 'bg-emerald-50', 'dark:bg-emerald-950/50', 'text-emerald-800', 'dark:text-emerald-200');
    state.quizScore += 10;
    state.quizStreak += 1;
    feedback.className = 'p-4 rounded-xl text-sm font-semibold bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200';
    feedback.innerHTML = `<div>🎉 Chính xác! (+10 điểm) Chuỗi đúng: ${state.quizStreak} câu liên tiếp 🔥</div>${sentenceExplain}`;
    window.VocabUI?.triggerCelebrateBurst?.('#quiz-streak');
    
    // Update SRS rating in background (Good)
    if (state.currentQuizWord) {
      authFetch('/api/words/review', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ word_id: state.currentQuizWord.id, quality: 4, mode: 'quiz' })
      }).catch(err => console.warn('Background quiz review update failed:', err));
    }
  } else {
    selectedBtn.classList.add('border-rose-500', 'bg-rose-50', 'dark:bg-rose-950/50', 'text-rose-800', 'dark:text-rose-200');
    state.quizStreak = 0;
    feedback.className = 'p-4 rounded-xl text-sm font-semibold bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-200';
    feedback.innerHTML = `<div>❌ Chưa chính xác! Đáp án đúng: <strong>"${escapeHtml(correctMeaning)}"</strong></div>${sentenceExplain}`;
  }

  document.getElementById('quiz-score').textContent = `Điểm: ${state.quizScore}`;
  document.getElementById('quiz-streak').textContent = `Chuỗi: ${state.quizStreak} 🔥`;
  document.getElementById('quiz-next-btn').classList.remove('hidden');
}

function speakQuizWord() {
  if (state.currentQuizWord) speakText(state.currentQuizWord.word);
}

// ==========================================
// 4. FILL IN THE BLANKS & COLLOCATION CLOZE MODE
// ==========================================
const CLOZE_STOP_WORDS = new Set([
  'a', 'an', 'the', 'of', 'to', 'in', 'on', 'at', 'for',
  "one's", 'someone', 'something'
]);
const PHRV_OBJECT_PLACEHOLDERS = new Set([
  'sb', 'sth', 'something', 'someone', 'somebody', 'oneself', 'sb/sth', 'sth/sb'
]);

function normalizeClozeStopToken(tok) {
  return String(tok || '')
    .replace(/^[.,!?;:"'()[\]]+|[.,!?;:"'()[\]]+$/g, '')
    .toLowerCase()
    .replace(/\u2019/g, "'");
}

function pickClozeToken(phrase, posRaw) {
  const raw = String(phrase || '').trim();
  const tokens = raw ? raw.split(/\s+/) : [];
  if (tokens.length === 0) {
    return { index: 0, answer: '', masked: '____' };
  }
  const posNorm = String(posRaw || '').trim().toLowerCase();
  let idx = 0;
  if (posNorm === 'phr.v' || posNorm === 'phrasal verb') {
    idx = tokens.length - 1;
    for (let i = tokens.length - 1; i >= 0; i--) {
      if (!PHRV_OBJECT_PLACEHOLDERS.has(normalizeClozeStopToken(tokens[i]))) {
        idx = i;
        break;
      }
    }
  } else if (posNorm === 'idiom') {
    idx = tokens.length - 1;
    for (let i = tokens.length - 1; i >= 0; i--) {
      if (!CLOZE_STOP_WORDS.has(normalizeClozeStopToken(tokens[i]))) {
        idx = i;
        break;
      }
    }
  } else {
    idx = 0;
    for (let i = 0; i < tokens.length; i++) {
      if (!CLOZE_STOP_WORDS.has(normalizeClozeStopToken(tokens[i]))) {
        idx = i;
        break;
      }
    }
  }
  const answer = tokens[idx];
  const maskedTokens = tokens.slice();
  maskedTokens[idx] = '____';
  return { index: idx, answer, masked: maskedTokens.join(' ') };
}

const UK_TO_US_SPELLING = {"colour":"color","colours":"colors","coloured":"colored","colouring":"coloring","colourful":"colorful","colourless":"colorless","labour":"labor","labours":"labors","laboured":"labored","labouring":"laboring","labourer":"laborer","labourers":"laborers","favour":"favor","favours":"favors","favoured":"favored","favouring":"favoring","favourite":"favorite","favourites":"favorites","favourable":"favorable","unfavourable":"unfavorable","honour":"honor","honours":"honors","honoured":"honored","honouring":"honoring","honourable":"honorable","dishonour":"dishonor","humour":"humor","humours":"humors","humoured":"humored","humourless":"humorless","neighbour":"neighbor","neighbours":"neighbors","neighbourhood":"neighborhood","neighbourhoods":"neighborhoods","neighbouring":"neighboring","behaviour":"behavior","behaviours":"behaviors","behavioural":"behavioral","flavour":"flavor","flavours":"flavors","flavoured":"flavored","flavouring":"flavoring","harbour":"harbor","harbours":"harbors","harboured":"harbored","harbouring":"harboring","rumour":"rumor","rumours":"rumors","rumoured":"rumored","vigour":"vigor","odour":"odor","odours":"odors","odourless":"odorless","armour":"armor","armoured":"armored","armoury":"armory","endeavour":"endeavor","endeavours":"endeavors","endeavoured":"endeavored","endeavouring":"endeavoring","saviour":"savior","saviours":"saviors","splendour":"splendor","vapour":"vapor","vapours":"vapors","parlour":"parlor","tumour":"tumor","tumours":"tumors","valour":"valor","clamour":"clamor","glamour":"glamor","fervour":"fervor","candour":"candor","rigour":"rigor","demeanour":"demeanor","centre":"center","centres":"centers","centred":"centered","theatre":"theater","theatres":"theaters","metre":"meter","metres":"meters","kilometre":"kilometer","kilometres":"kilometers","centimetre":"centimeter","centimetres":"centimeters","millimetre":"millimeter","millimetres":"millimeters","litre":"liter","litres":"liters","fibre":"fiber","fibres":"fibers","calibre":"caliber","sombre":"somber","spectre":"specter","lustre":"luster","defence":"defense","defences":"defenses","offence":"offense","offences":"offenses","pretence":"pretense","licence":"license","licences":"licenses","catalogue":"catalog","catalogues":"catalogs","dialogue":"dialog","dialogues":"dialogs","analogue":"analog","monologue":"monolog","prologue":"prolog","travelling":"traveling","travelled":"traveled","traveller":"traveler","travellers":"travelers","cancelling":"canceling","cancelled":"canceled","modelling":"modeling","modelled":"modeled","labelling":"labeling","labelled":"labeled","levelling":"leveling","levelled":"leveled","counselling":"counseling","counselled":"counseled","counsellor":"counselor","counsellors":"counselors","signalling":"signaling","signalled":"signaled","fuelling":"fueling","fuelled":"fueled","fulfil":"fulfill","fulfils":"fulfills","fulfilment":"fulfillment","enrol":"enroll","enrols":"enrolls","enrolment":"enrollment","skilful":"skillful","wilful":"willful","jewellery":"jewelry","marvellous":"marvelous","sceptical":"skeptical","sceptic":"skeptic","sceptics":"skeptics","scepticism":"skepticism","grey":"gray","ageing":"aging","judgement":"judgment","judgements":"judgments","acknowledgement":"acknowledgment","programme":"program","programmes":"programs","plough":"plow","mould":"mold","smoulder":"smolder","artefact":"artifact","artefacts":"artifacts","cosy":"cozy","tyre":"tire","tyres":"tires","kerb":"curb","aluminium":"aluminum","aeroplane":"airplane","aeroplanes":"airplanes","pyjamas":"pajamas","draught":"draft","draughts":"drafts"};

function normalizeEnSpelling(text) {
  let s = String(text || '').trim().toLowerCase();
  s = s.replace(/\b[a-z]+\b/g, (w) => UK_TO_US_SPELLING[w] || w);
  return s
    .replace(/ize\b/g, 'ise')
    .replace(/izes\b/g, 'ises')
    .replace(/ized\b/g, 'ised')
    .replace(/izing\b/g, 'ising')
    .replace(/ization\b/g, 'isation')
    .replace(/izations\b/g, 'isations')
    .replace(/yze\b/g, 'yse')
    .replace(/yzes\b/g, 'yses')
    .replace(/yzed\b/g, 'ysed')
    .replace(/yzing\b/g, 'ysing');
}

function setFillMode(mode) {
  state.fillMode = mode === 'phrase9' ? 'phrase9' : 'normal';
  const btnNorm = document.getElementById('fill-mode-normal');
  const btnP9 = document.getElementById('fill-mode-phrase9');
  const activeCls = ['bg-white', 'dark:bg-zinc-800', 'text-indigo-600', 'dark:text-indigo-400', 'shadow-sm'];
  const idleCls = ['text-slate-500', 'dark:text-zinc-400'];
  if (btnNorm && btnP9) {
    if (state.fillMode === 'phrase9') {
      btnP9.classList.add(...activeCls);
      btnP9.classList.remove(...idleCls);
      btnNorm.classList.remove(...activeCls);
      btnNorm.classList.add(...idleCls);
    } else {
      btnNorm.classList.add(...activeCls);
      btnNorm.classList.remove(...idleCls);
      btnP9.classList.remove(...activeCls);
      btnP9.classList.add(...idleCls);
    }
  }
  initFillBlank();
}

function shuffleFillPool(items) {
  const copy = items.slice();
  for (let i = copy.length - 1; i > 0; i--) {
    const j = Math.floor(Math.random() * (i + 1));
    const tmp = copy[i];
    copy[i] = copy[j];
    copy[j] = tmp;
  }
  return copy;
}

function getActiveFillPool() {
  if (!state.words || state.words.length === 0) return [];
  if (state.fillMode === 'phrase9') {
    return state.words.filter(w => PHRASE9_POS_SET.has(String(w.pos_raw || '').toLowerCase()));
  }
  const filtered = state.words.filter(w => {
    const s = formatCleanSentence(w.example_sentence, w.word);
    return s && s.toLowerCase().includes(w.word.toLowerCase());
  });
  return filtered.length > 0 ? filtered : state.words;
}

function initFillBlank() {
  const pool = getActiveFillPool();
  state.fillQuestions = shuffleFillPool(pool);
  state.fillIndex = 0;
  state.currentFillWord = null;
  state.currentClozeToken = null;
  nextFillQuestion();
}

function nextFillQuestion() {
  state.currentClozeToken = null;
  if (!state.words || state.words.length === 0) {
    const meaningEl = document.getElementById('fill-meaning');
    const sentenceEl = document.getElementById('fill-sentence');
    const inputEl = document.getElementById('fill-input');
    const hintEl = document.getElementById('fill-hint-text');
    const resultBox = document.getElementById('fill-result-box');
    const nextBtn = document.getElementById('fill-next-btn');
    const fillCounterEl = document.getElementById('fill-counter');
    if (meaningEl) meaningEl.textContent = 'Kho từ đang trống';
    if (sentenceEl) sentenceEl.innerHTML = '<span class="text-slate-400 italic">Vui lòng tải lên tài liệu hoặc thêm từ vựng để bắt đầu luyện tập điền từ.</span>';
    if (inputEl) { inputEl.value = ''; inputEl.disabled = true; }
    if (hintEl) hintEl.textContent = '';
    if (resultBox) resultBox.classList.add('hidden');
    if (nextBtn) nextBtn.classList.add('hidden');
    if (fillCounterEl) fillCounterEl.textContent = '0/0';
    return;
  }

  const pool = getActiveFillPool();
  if (pool.length === 0) {
    const meaningEl = document.getElementById('fill-meaning');
    const sentenceEl = document.getElementById('fill-sentence');
    const inputEl = document.getElementById('fill-input');
    const hintEl = document.getElementById('fill-hint-text');
    const resultBox = document.getElementById('fill-result-box');
    const nextBtn = document.getElementById('fill-next-btn');
    const fillCounterEl = document.getElementById('fill-counter');
    if (meaningEl) meaningEl.textContent = state.fillMode === 'phrase9' ? 'Chưa có cụm từ 9+ trong bộ lọc hiện tại' : 'Kho từ đang trống';
    if (sentenceEl) sentenceEl.innerHTML = '<span class="text-slate-400 italic">Hãy nhập bộ từ có cụm danh từ, cụm động từ hoặc thành ngữ để luyện Collocation Cloze.</span>';
    if (inputEl) { inputEl.value = ''; inputEl.disabled = true; }
    if (hintEl) hintEl.textContent = '';
    if (resultBox) resultBox.classList.add('hidden');
    if (nextBtn) nextBtn.classList.add('hidden');
    if (fillCounterEl) fillCounterEl.textContent = '0/0';
    return;
  }

  if (!Array.isArray(state.fillQuestions) || state.fillQuestions.length === 0) {
    state.fillQuestions = shuffleFillPool(pool);
    state.fillIndex = 0;
  }

  const total = state.fillQuestions.length;
  const counterPrefix = state.fillMode === 'phrase9' ? 'Cụm' : 'Câu';

  if (state.fillIndex >= total) {
    state.currentFillWord = null;
    const meaningEl = document.getElementById('fill-meaning');
    const sentenceEl = document.getElementById('fill-sentence');
    const inputEl = document.getElementById('fill-input');
    const hintEl = document.getElementById('fill-hint-text');
    const resultBox = document.getElementById('fill-result-box');
    const nextBtn = document.getElementById('fill-next-btn');
    const fillCounterEl = document.getElementById('fill-counter');
    if (meaningEl) meaningEl.textContent = '🎉 Hoàn thành toàn bộ phiên điền từ!';
    if (sentenceEl) {
      sentenceEl.innerHTML = `<div class="not-italic flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-4 rounded-2xl bg-emerald-50 dark:bg-emerald-950/40 border border-emerald-200 dark:border-emerald-800/60 text-emerald-800 dark:text-emerald-200 text-sm font-semibold"><span>Bạn đã hoàn thành tất cả ${total}/${total} mục trong bộ lọc hiện tại.</span><button type="button" onclick="initFillBlank()" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl shadow-sm transition cursor-pointer whitespace-nowrap">Luyện vòng mới</button></div>`;
    }
    if (inputEl) { inputEl.value = ''; inputEl.disabled = true; }
    if (hintEl) hintEl.textContent = '';
    if (resultBox) resultBox.classList.add('hidden');
    if (nextBtn) nextBtn.classList.add('hidden');
    if (fillCounterEl) fillCounterEl.textContent = `${counterPrefix} ${total}/${total}`;
    return;
  }

  const target = state.fillQuestions[state.fillIndex];
  state.fillIndex += 1;
  state.currentFillWord = target;

  if (state.fillMode === 'phrase9') {
    const rawPhrase = decodeHtmlEntities(target.word || '');
    const cloze = pickClozeToken(rawPhrase, target.pos_raw || '');
    state.currentClozeToken = cloze;

    document.getElementById('fill-meaning').textContent = cleanVietnamese(target.meaning_vi);
    const inputEl = document.getElementById('fill-input');
    inputEl.value = '';
    inputEl.disabled = false;
    inputEl.focus();
    document.getElementById('fill-hint-text').textContent = '';
    document.getElementById('fill-result-box').classList.add('hidden');
    document.getElementById('fill-next-btn').classList.add('hidden');

    const fillCounterEl = document.getElementById('fill-counter');
    if (fillCounterEl) fillCounterEl.textContent = `Cụm ${state.fillIndex}/${total}`;

    const blankBadge = '<span class="bg-violet-100 dark:bg-violet-950/60 text-violet-700 dark:text-violet-300 font-bold px-2 py-0.5 rounded">____</span>';
    const maskedHtml = escapeHtml(cloze.masked).replace('____', blankBadge);
    const rawSentence = (target.example_sentence || '').trim();
    const escPhraseRe = new RegExp(escapeRegex(rawPhrase), 'i');

    if (rawSentence && escPhraseRe.test(rawSentence)) {
      const m = rawSentence.match(escPhraseRe);
      const start = m.index;
      const end = start + m[0].length;
      const before = escapeHtml(rawSentence.slice(0, start));
      const after = escapeHtml(rawSentence.slice(end));
      document.getElementById('fill-sentence').innerHTML = `"${before}<strong class="not-italic text-indigo-700 dark:text-indigo-300">${maskedHtml}</strong>${after}"`;
    } else {
      document.getElementById('fill-sentence').innerHTML = `<span class="not-italic font-bold text-indigo-700 dark:text-indigo-300">${maskedHtml}</span>`;
    }
    return;
  }

  document.getElementById('fill-meaning').textContent = cleanVietnamese(target.meaning_vi);
  document.getElementById('fill-input').value = '';
  document.getElementById('fill-input').disabled = false;
  document.getElementById('fill-input').focus();
  document.getElementById('fill-hint-text').textContent = '';
  document.getElementById('fill-result-box').classList.add('hidden');
  document.getElementById('fill-next-btn').classList.add('hidden');

  // Mask the word in sentence safely
  let rawSentence = formatCleanSentence(target.example_sentence, target.word);
  if (!rawSentence || rawSentence.trim() === '') {
    rawSentence = `In everyday communication, we use "${target.word}" to mean: ${cleanVietnamese(target.meaning_vi)}.`;
  }

  // Update dynamic question counter
  const fillCounterEl = document.getElementById('fill-counter');
  if (fillCounterEl) {
    fillCounterEl.textContent = `Câu ${state.fillIndex}/${total}`;
  }

  // Extract contextual inflected form from sentence using raw target.word
  const rawWord = decodeHtmlEntities(target.word || '');
  const escapedRawWord = rawWord.replace(/[.*+?^${}()|[\]\\]/g, '\\$&');
  let matchedForm = null;
  const rawMatch = rawSentence.match(new RegExp(`\\b${escapedRawWord}\\w*\\b`, 'i'));
  if (rawMatch) {
    matchedForm = rawMatch[0].toLowerCase();
  }
  state.currentFillMatchedForm = matchedForm;

  // Mask in sentence safely without HTML entity corruption
  const maskSpan = '<span class="bg-indigo-100 dark:bg-indigo-950/60 text-indigo-700 dark:text-indigo-300 font-bold px-2 py-0.5 rounded">______</span>';
  let activeRegex = new RegExp(`\\b${escapedRawWord}\\w*\\b`, 'gi');
  if (!activeRegex.test(rawSentence)) {
    activeRegex = new RegExp(escapedRawWord, 'gi');
  }
  activeRegex.lastIndex = 0;

  let maskedSentence = '';
  let lastIdx = 0;
  let match;
  let hasMasked = false;
  while ((match = activeRegex.exec(rawSentence)) !== null) {
    hasMasked = true;
    maskedSentence += escapeHtml(rawSentence.slice(lastIdx, match.index)) + maskSpan;
    lastIdx = match.index + match[0].length;
  }
  if (hasMasked) {
    maskedSentence += escapeHtml(rawSentence.slice(lastIdx));
  } else {
    maskedSentence = escapeHtml(rawSentence);
  }
  document.getElementById('fill-sentence').innerHTML = `"${maskedSentence}"`;
}

function showFillHint() {
  if (!state.currentFillWord) return;
  if (state.fillMode === 'phrase9' && state.currentClozeToken && state.currentClozeToken.answer) {
    const ans = state.currentClozeToken.answer;
    document.getElementById('fill-hint-text').textContent =
      `Bắt đầu bằng: "${ans.slice(0, 1).toUpperCase()}..." (${ans.length} ký tự)`;
    return;
  }
  const w = state.currentFillWord.word;
  const hint = `Bắt đầu bằng: "${w.slice(0, 2).toUpperCase()}..." (${w.length} ký tự, loại từ: ${state.currentFillWord.pos || 'word'})`;
  document.getElementById('fill-hint-text').textContent = hint;
}

function checkFillAnswer() {
  if (!state.currentFillWord) return;
  const inputRaw = document.getElementById('fill-input').value;
  const input = inputRaw.trim().toLowerCase();
  const box = document.getElementById('fill-result-box');
  box.classList.remove('hidden');

  if (state.fillMode === 'phrase9' && state.currentClozeToken) {
    const expected = state.currentClozeToken.answer || '';
    const isMatch = normalizeEnSpelling(inputRaw) === normalizeEnSpelling(expected);
    if (isMatch) {
      box.className = 'p-4 rounded-xl text-sm font-semibold bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200';
      box.textContent = `🎉 Chính xác! Cụm đầy đủ: "${state.currentFillWord.word}".`;
      speakText(state.currentFillWord.word);
      document.getElementById('fill-input').disabled = true;
      const nextBtn = document.getElementById('fill-next-btn');
      if (nextBtn) {
        nextBtn.classList.remove('hidden');
        nextBtn.focus();
      }
      authFetch('/api/words/review', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ word_id: state.currentFillWord.id, quality: 5, mode: 'cloze' })
      }).then(() => { loadStats(); loadExamDeckTree(); }).catch(err => console.warn('Cloze review update failed:', err));
    } else {
      box.className = 'p-4 rounded-xl text-sm font-semibold bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-200';
      box.textContent = 'Chưa đúng! Thử lại hoặc nhấn "Gợi ý chữ cái đầu".';
    }
    return;
  }

  const target = state.currentFillWord.word.trim().toLowerCase();
  const matchedForm = (state.currentFillMatchedForm || '').trim().toLowerCase();

  // Fair answer evaluation: support base form, sentence matched inflection, or regular inflections
  const isMatch = (input === target) ||
    (matchedForm && input === matchedForm) ||
    (input === target + 's') || (input === target + 'es') ||
    (input === target + 'ed') || (input === target + 'd') ||
    (input === target + 'ing') ||
    (target.endsWith('e') && input === target.slice(0, -1) + 'ing') ||
    (target.endsWith('e') && input === target.slice(0, -1) + 'ed') ||
    (target.endsWith('y') && input === target.slice(0, -1) + 'ies') ||
    (target.endsWith('y') && input === target.slice(0, -1) + 'ied');

  if (isMatch) {
    box.className = 'p-4 rounded-xl text-sm font-semibold bg-emerald-50 dark:bg-emerald-950/50 border border-emerald-200 dark:border-emerald-800 text-emerald-800 dark:text-emerald-200';
    const displayedWord = (input === target) ? target : `${input} (${target})`;
    box.textContent = `🎉 Hoàn hảo! Bạn đã điền chính xác từ "${displayedWord}".`;
    speakText(target);
    document.getElementById('fill-input').disabled = true;
    const nextBtn = document.getElementById('fill-next-btn');
    if (nextBtn) {
      nextBtn.classList.remove('hidden');
      nextBtn.focus();
    }

    // Background SRS update
    authFetch('/api/words/review', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word_id: state.currentFillWord.id, quality: 5, mode: 'fill' })
    }).catch(err => console.warn('Background fill review update failed:', err));
  } else {
    box.className = 'p-4 rounded-xl text-sm font-semibold bg-rose-50 dark:bg-rose-950/50 border border-rose-200 dark:border-rose-800 text-rose-800 dark:text-rose-200';
    box.textContent = `Chưa đúng! Thử lại hoặc nhấn "Gợi ý chữ cái đầu".`;
  }
}

function clearMatchTimeouts() {
  if (state.matchTimeouts && state.matchTimeouts.length > 0) {
    state.matchTimeouts.forEach(t => clearTimeout(t));
    state.matchTimeouts = [];
  }
}

// ==========================================
// 5. WORD MATCHING GAME MODE
// ==========================================
function startMatchGame() {
  const grid = document.getElementById('match-grid');

  if (!state.words || state.words.length < 4) {
    if (grid) {
      grid.innerHTML = `
        <div class="col-span-full py-16 text-center space-y-3">
          <p class="text-sm font-semibold text-slate-400">Trò chơi cần ít nhất 4 từ vựng trong kho để ghép cặp thẻ.</p>
          <button onclick="openPremadeDecksModal()" class="px-5 py-2.5 bg-indigo-600 hover:bg-indigo-700 text-white font-bold rounded-xl shadow-sm transition cursor-pointer">
            Nạp bộ từ mẫu từ Thư viện
          </button>
        </div>
      `;
    }
    showToast('Cần ít nhất 4 từ vựng để chơi trò chơi ghép thẻ.');
    return;
  }

  // Stop previous timer & timeouts
  if (state.matchTimerInterval) clearInterval(state.matchTimerInterval);
  clearMatchTimeouts();
  state.matchSeconds = 0;
  state.matchErrors = 0;
  state.matchStreak = 0;
  state.matchMaxStreak = 0;
  state.matchLiveScore = 0;
  document.getElementById('match-timer').textContent = '00:00';
  const liveScoreEl = document.getElementById('match-live-score');
  if (liveScoreEl) liveScoreEl.textContent = '0';
  document.getElementById('match-win-banner').classList.add('hidden');

  // Select up to 6 words with distinct definitions to eliminate card matching collisions
  const sampleCount = Math.min(6, state.words.length);
  const shuffledCandidates = fisherYatesShuffle(state.words);
  const selectedWords = [];
  const usedMeanings = new Set();

  for (const w of shuffledCandidates) {
    const fmt = formatQuizChoice(w.meaning_vi);
    if (fmt && !usedMeanings.has(fmt)) {
      usedMeanings.add(fmt);
      selectedWords.push(w);
      if (selectedWords.length >= sampleCount) break;
    }
  }
  if (selectedWords.length < sampleCount) {
    for (const w of shuffledCandidates) {
      if (!selectedWords.includes(w)) {
        selectedWords.push(w);
        if (selectedWords.length >= sampleCount) break;
      }
    }
  }
  state.currentMatchWords = selectedWords;

  // Generate 12 cards (6 English, 6 Vietnamese)
  let cards = [];
  selectedWords.forEach(w => {
    const fmtDef = formatQuizChoice(w.meaning_vi);
    cards.push({ id: w.id, text: decodeHtmlEntities(w.word || ''), type: 'en', definition: fmtDef });
    cards.push({ id: w.id, text: fmtDef, type: 'vi', definition: fmtDef });
  });

  // Shuffle cards
  cards = fisherYatesShuffle(cards);
  state.matchCards = cards;
  state.selectedMatchCards = [];
  state.matchedPairsCount = 0;

  if (grid) grid.innerHTML = '';

  cards.forEach((card, idx) => {
    const el = document.createElement('div');
    el.className = 'match-card uiv-glass-card uiv-tilt-card p-3 sm:p-5 rounded-2xl border-2 border-slate-200 dark:border-zinc-800 bg-slate-50 dark:bg-zinc-900 flex items-center justify-center text-center font-bold text-xs sm:text-sm md:text-base text-slate-800 dark:text-zinc-100 min-h-[90px] sm:min-h-[110px] shadow-sm cursor-pointer select-none transition-all duration-200 break-words';
    el.textContent = card.text;
    el.setAttribute('role', 'button');
    el.setAttribute('tabindex', '0');
    el.setAttribute('aria-label', `${card.type === 'en' ? 'Tiếng Anh' : 'Nghĩa'}: ${card.text}`);
    el.onclick = () => handleMatchCardClick(el, card);
    el.onkeydown = (e) => {
      if (e.key === 'Enter' || e.key === ' ') {
        e.preventDefault();
        handleMatchCardClick(el, card);
      }
    };
    grid.appendChild(el);
  });

  // Start timer
  state.matchTimerInterval = setInterval(() => {
    state.matchSeconds++;
    const mins = String(Math.floor(state.matchSeconds / 60)).padStart(2, '0');
    const secs = String(state.matchSeconds % 60).padStart(2, '0');
    document.getElementById('match-timer').textContent = `${mins}:${secs}`;
  }, 1000);
}

function handleMatchCardClick(el, card) {
  if (el.classList.contains('matched') || el.classList.contains('selected')) return;
  if (state.selectedMatchCards.length >= 2) return;

  el.classList.add('selected');
  state.selectedMatchCards.push({ el, card });

  if (state.selectedMatchCards.length === 2) {
    const [first, second] = state.selectedMatchCards;
    
    // Check match condition: same word id or matching definition across en & vi
    const isMatch = (first.card.id === second.card.id && first.card.type !== second.card.type) ||
      (first.card.type !== second.card.type && first.card.definition && first.card.definition === second.card.definition);

    if (isMatch) {
      state.matchStreak = (state.matchStreak || 0) + 1;
      state.matchMaxStreak = Math.max(state.matchMaxStreak || 0, state.matchStreak);
      const currentScore = Math.max(100, Math.round(1000 + Math.max(0, 500 - state.matchSeconds * 10) + ((state.matchMaxStreak || 0) * 50) - ((state.matchErrors || 0) * 40)));
      state.matchLiveScore = currentScore;
      const liveScoreEl = document.getElementById('match-live-score');
      if (liveScoreEl) liveScoreEl.textContent = currentScore;
      window.VocabUI?.triggerCelebrateBurst?.('#match-live-score');

      const t = setTimeout(() => {
        first.el.classList.remove('selected');
        second.el.classList.remove('selected');
        first.el.classList.add('matched');
        second.el.classList.add('matched');
        state.selectedMatchCards = [];
        state.matchedPairsCount++;

        // Pronounce if it's english
        const enCard = first.card.type === 'en' ? first.card : second.card;
        speakText(enCard.text);

        if (state.matchedPairsCount === state.matchCards.length / 2) {
          // Game won!
          clearInterval(state.matchTimerInterval);
          state.matchTimerInterval = null;
          const finalScore = Math.max(100, Math.round(1000 + Math.max(0, 500 - state.matchSeconds * 10) + ((state.matchMaxStreak || 0) * 50) - ((state.matchErrors || 0) * 40)));
          const banner = document.getElementById('match-win-banner');
          if (banner) banner.classList.remove('hidden');
          const finalScoreEl = document.getElementById('match-final-score');
          if (finalScoreEl) finalScoreEl.textContent = `Điểm số: ${finalScore} điểm ⭐ (Chuỗi tối đa: ${state.matchMaxStreak || 0} 🔥, Lỗi: ${state.matchErrors || 0})`;
          const finalTimeEl = document.getElementById('match-final-time');
          if (finalTimeEl) finalTimeEl.textContent = `Thời gian hoàn thành: ${state.matchSeconds} giây!`;
          triggerConfetti();

          // Background SRS update for all matched words
          if (state.currentMatchWords && Array.isArray(state.currentMatchWords)) {
            state.currentMatchWords.forEach(w => {
              if (w && w.id) {
                authFetch('/api/words/review', {
                  method: 'POST',
                  headers: { 'Content-Type': 'application/json' },
                  body: JSON.stringify({ word_id: w.id, quality: 4, mode: 'match' })
                }).catch(err => console.warn('Match game background review update failed:', err));
              }
            });
          }
        }
      }, 300);
      state.matchTimeouts.push(t);
    } else {
      // Wrong match
      state.matchStreak = 0;
      state.matchErrors = (state.matchErrors || 0) + 1;
      const currentScore = Math.max(100, Math.round(1000 + Math.max(0, 500 - state.matchSeconds * 10) + ((state.matchMaxStreak || 0) * 50) - ((state.matchErrors || 0) * 40)));
      state.matchLiveScore = currentScore;
      const liveScoreEl = document.getElementById('match-live-score');
      if (liveScoreEl) liveScoreEl.textContent = currentScore;

      const t1 = setTimeout(() => {
        first.el.classList.add('wrong');
        second.el.classList.add('wrong');
      }, 200);

      const t2 = setTimeout(() => {
        first.el.classList.remove('selected', 'wrong');
        second.el.classList.remove('selected', 'wrong');
        state.selectedMatchCards = [];
      }, 700);
      state.matchTimeouts.push(t1, t2);
    }
  }
}

// ==========================================
// 6. SMART THESAURUS & DICTIONARY MODE
// ==========================================
let thesaurusAbortCtrl = null;
let isThesaurusDelegated = false;

function setupThesaurusDelegation() {
  if (isThesaurusDelegated) return;
  isThesaurusDelegated = true;

  ['thesaurus-synonyms-grid', 'thesaurus-antonyms-grid'].forEach(containerId => {
    const el = document.getElementById(containerId);
    if (!el) return;
    el.addEventListener('click', (e) => {
      const card = e.target.closest('.thesaurus-item-card');
      if (!card) return;

      const rawWord = card.dataset.word ? decodeURIComponent(card.dataset.word) : '';
      const rawMeaning = card.dataset.meaning ? decodeURIComponent(card.dataset.meaning) : '';
      if (!rawWord) return;

      const speakBtn = e.target.closest('.thesaurus-btn-speak');
      if (speakBtn) {
        speakText(rawWord);
        return;
      }

      const saveBtn = e.target.closest('.thesaurus-btn-save');
      if (saveBtn) {
        saveQuickThesaurusWord(saveBtn, rawWord, rawMeaning, card);
        return;
      }

      const trigger = e.target.closest('.thesaurus-lookup-trigger');
      if (trigger) {
        quickThesaurusLookup(rawWord);
        return;
      }
    });
  });
}

function initThesaurus() {
  setupThesaurusDelegation();
  const input = document.getElementById('thesaurus-input');
  if (input) {
    input.focus();
  }
}

function executeThesaurusSearch() {
  const input = document.getElementById('thesaurus-input');
  const word = (input?.value || '').trim();
  if (!word) {
    showToast('Vui lòng nhập từ tiếng Anh cần tra cứu.');
    if (input) input.focus();
    return;
  }
  searchThesaurus(word);
}

function quickThesaurusLookup(word, context) {
  const cleanWord = normalizeLookupWord(word);
  const input = document.getElementById('thesaurus-input');
  if (input) {
    input.value = cleanWord;
    toggleThesaurusClearBtn(cleanWord);
  }
  searchThesaurus(cleanWord, context);
}

function toggleThesaurusClearBtn(val) {
  const clearBtn = document.getElementById('thesaurus-btn-clear');
  if (!clearBtn) return;
  if (val && val.trim().length > 0) {
    clearBtn.classList.remove('hidden');
  } else {
    clearBtn.classList.add('hidden');
  }
}

function clearThesaurusInput() {
  const input = document.getElementById('thesaurus-input');
  if (input) {
    input.value = '';
    input.focus();
  }
  toggleThesaurusClearBtn('');
}

function openThesaurusFromReader() {
  const word = state.activeLookupWord;
  if (!word) {
    showToast('Chưa chọn từ vựng nào trong bài đọc.');
    return;
  }
  const cleanWord = normalizeLookupWord(word);
  // Truyền ngữ cảnh câu từ bài đọc sang Thesaurus để tra cứu chính xác từ đa nghĩa
  const context = state.activeLookupContext || '';
  switchTab('thesaurus');
  quickThesaurusLookup(cleanWord, context);
}

function speakThesaurusHeadword() {
  if (state.thesaurusData && state.thesaurusData.word) {
    speakText(state.thesaurusData.word);
  }
}

// BỘ TĂNG TỐC: Tách riêng logic render để dùng chung cho cache hit và API response
function renderThesaurusResult(data) {
  const emptyEl = document.getElementById('thesaurus-empty-state');
  const loadingEl = document.getElementById('thesaurus-loading-state');
  const errorEl = document.getElementById('thesaurus-error-state');
  const resultEl = document.getElementById('thesaurus-result-container');

  if (errorEl) errorEl.classList.add('hidden');
  state.thesaurusData = data;

  // Cập nhật badge engine thực tế cho Thesaurus
  const thesaurusBadge = document.getElementById('thesaurus-engine-badge');
  if (thesaurusBadge && data) {
    const providerId = normalizeAiProvider(data.ai_provider || state.aiProvider);
    const providerLabel = (AI_PROVIDERS_CONFIG[providerId] && AI_PROVIDERS_CONFIG[providerId].label) || providerId;
    const modelLabel = data.ai_model || state.aiModel;
    const badgeText = data.engine === 'ai'
      ? `${providerLabel} (${modelLabel}) + Datamuse`
      : 'Datamuse + Google GTX';
    setBadgeLabel(thesaurusBadge, badgeText);
  }

  if (data && data.not_found) {
    document.getElementById('thesaurus-headword').textContent = data.word || '';
    document.getElementById('thesaurus-ipa').textContent = '';
    const posEl = document.getElementById('thesaurus-pos');
    if (posEl) posEl.textContent = 'Chưa xác định';
    document.getElementById('thesaurus-meaning-vi').textContent = 'Không tìm thấy từ này trong từ điển';

    const exampleBox = document.getElementById('thesaurus-example-box');
    if (exampleBox) exampleBox.classList.add('hidden');
    const levelEl = document.getElementById('thesaurus-level');
    if (levelEl) levelEl.classList.add('hidden');

    const saveBtn = document.getElementById('thesaurus-btn-add-deck');
    if (saveBtn) {
      saveBtn.disabled = true;
      saveBtn.classList.add('hidden');
    }
    const badge = document.getElementById('thesaurus-saved-badge');
    if (badge) {
      badge.className = 'px-3 py-1 text-xs font-bold rounded-full bg-slate-100 dark:bg-white/10 text-slate-400 dark:text-zinc-500 border border-transparent';
      badge.textContent = 'Không khả dụng';
    }

    renderThesaurusList('thesaurus-synonyms-grid', 'thesaurus-syn-count', [], 'synonym');
    renderThesaurusList('thesaurus-antonyms-grid', 'thesaurus-ant-count', [], 'antonym');

    if (loadingEl) loadingEl.classList.add('hidden');
    if (emptyEl) emptyEl.classList.add('hidden');
    if (resultEl) resultEl.classList.remove('hidden');
    refreshIcons(resultEl || document.getElementById('pane-thesaurus'));
    return;
  }

  // Render Headword Overview
  document.getElementById('thesaurus-headword').textContent = data.word;
  document.getElementById('thesaurus-ipa').textContent = data.ipa || `/${data.word}/`;
  document.getElementById('thesaurus-pos').textContent = data.pos || 'vocabulary';
  const headwordMeaning = (data.meaning_vi && data.meaning_vi.toLowerCase().trim() !== (data.word || '').toLowerCase().trim())
    ? cleanVietnamese(data.meaning_vi)
    : 'Đang cập nhật';
  document.getElementById('thesaurus-meaning-vi').textContent = headwordMeaning;

  // Example Box
  const exEn = document.getElementById('thesaurus-example-en');
  const exVi = document.getElementById('thesaurus-example-vi');
  if (data.example_sentence) {
    exEn.innerHTML = `&ldquo;${highlightWordInSentence(data.example_sentence, data.word)}&rdquo;`;
    exVi.textContent = data.example_vi ? `Dịch: "${data.example_vi}"` : '';
    document.getElementById('thesaurus-example-box').classList.remove('hidden');
  } else {
    document.getElementById('thesaurus-example-box').classList.add('hidden');
  }

  // Saved Status Badge & Add button
  updateThesaurusSavedState(data.is_saved);

  // Cập nhật CEFR level badge
  const levelEl = document.getElementById('thesaurus-level');
  if (levelEl) {
    levelEl.textContent = data.cefr_level || '';
    levelEl.classList.toggle('hidden', !data.cefr_level);
  }

  // Render Synonyms
  renderThesaurusList('thesaurus-synonyms-grid', 'thesaurus-syn-count', data.synonyms || [], 'synonym');

  // Render Antonyms
  renderThesaurusList('thesaurus-antonyms-grid', 'thesaurus-ant-count', data.antonyms || [], 'antonym');

  if (loadingEl) loadingEl.classList.add('hidden');
  if (emptyEl) emptyEl.classList.add('hidden');
  if (resultEl) resultEl.classList.remove('hidden');
  refreshIcons(resultEl || document.getElementById('pane-thesaurus'));
}

function renderThesaurusInitialFast(data) {
  if (!data || data.not_found || data.untranslated) return;
  const emptyEl = document.getElementById('thesaurus-empty-state');
  const loadingEl = document.getElementById('thesaurus-loading-state');
  const errorEl = document.getElementById('thesaurus-error-state');
  const resultEl = document.getElementById('thesaurus-result-container');

  if (emptyEl) emptyEl.classList.add('hidden');
  if (loadingEl) loadingEl.classList.add('hidden');
  if (errorEl) errorEl.classList.add('hidden');
  if (resultEl) resultEl.classList.remove('hidden');

  // Render ngay lập tức dữ liệu từ vựng ngoại tuyến O(1)
  document.getElementById('thesaurus-headword').textContent = data.word;
  document.getElementById('thesaurus-ipa').textContent = data.ipa || `/${data.word}/`;
  document.getElementById('thesaurus-pos').textContent = data.pos || 'vocabulary';
  const meaning = cleanVietnamese(data.meaning_vi || data.word);
  document.getElementById('thesaurus-meaning-vi').textContent = meaning;

  const levelEl = document.getElementById('thesaurus-level');
  if (levelEl) {
    levelEl.textContent = data.cefr_level || 'B1';
    levelEl.classList.remove('hidden');
  }

  // Cập nhật trạng thái đã lưu
  const isSaved = (state.words || []).some(w => w.word.toLowerCase() === data.word.toLowerCase());
  updateThesaurusSavedState(isSaved);

  // Ẩn câu ví dụ cũ của từ trước ngay lập tức để không bao giờ bị lẫn lộn câu ví dụ
  const exampleBox = document.getElementById('thesaurus-example-box');
  const exEn = document.getElementById('thesaurus-example-en');
  const exVi = document.getElementById('thesaurus-example-vi');
  if (data.example_sentence && data.example_sentence.trim()) {
    if (exEn) exEn.innerHTML = `&ldquo;${highlightWordInSentence(data.example_sentence, data.word)}&rdquo;`;
    if (exVi) exVi.textContent = data.example_vi ? `Dịch: "${data.example_vi}"` : '';
    if (exampleBox) exampleBox.classList.remove('hidden');
  } else {
    if (exampleBox) exampleBox.classList.add('hidden');
  }

  // Hiển thị khung chờ nạp từ đồng nghĩa / trái nghĩa thanh lịch mà không che mất định nghĩa từ vựng
  const synGrid = document.getElementById('thesaurus-synonyms-grid');
  const antGrid = document.getElementById('thesaurus-antonyms-grid');
  const synCount = document.getElementById('thesaurus-syn-count');
  const antCount = document.getElementById('thesaurus-ant-count');
  if (synCount) synCount.textContent = '...';
  if (antCount) antCount.textContent = '...';

  if (synGrid) {
    synGrid.innerHTML = `
      <div class="col-span-full p-4 rounded-2xl bg-indigo-50/60 dark:bg-indigo-950/20 text-indigo-600 dark:text-indigo-400 text-xs font-semibold flex items-center space-x-2 animate-pulse">
        <i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i>
        <span>Đang nạp mạng lưới từ đồng nghĩa...</span>
      </div>`;
  }
  if (antGrid) {
    antGrid.innerHTML = `
      <div class="col-span-full p-4 rounded-2xl bg-slate-50 dark:bg-zinc-900/40 text-slate-500 dark:text-zinc-400 text-xs font-semibold flex items-center space-x-2 animate-pulse">
        <i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i>
        <span>Đang nạp từ trái nghĩa...</span>
      </div>`;
  }
  refreshIcons(resultEl || document.getElementById('pane-thesaurus'));
}

async function searchThesaurus(rawWord, rawContext) {
  const word = normalizeLookupWord(rawWord).toLowerCase();
  const context = (rawContext || '').trim();
  if (!word) return;

  let fullThesaurusRendered = false;
  state.activeThesaurusWord = word;
  const errStateEl = document.getElementById('thesaurus-error-state');
  if (errStateEl) errStateEl.classList.add('hidden');

  // BỘ TĂNG TỐC 1: Kiểm tra cache client trước — hiển thị tức thời 0ms nếu đã tra
  const aiSig = isAiConfigured() ? `${state.aiProvider}:${state.aiModel}:${state.aiBaseUrl}` : 'offline';
  const cacheKey = `${word}:${context}:${aiSig}`;
  if (thesaurusCache.has(cacheKey)) {
    const cachedData = thesaurusCache.get(cacheKey);
    setupThesaurusDelegation();
    renderThesaurusResult(cachedData);
    return;
  }

  setupThesaurusDelegation();

  // BỘ TĂNG TỐC 2: Hiển thị TỨC THÌ (< 2ms) từ điển 108K ngoại tuyến!
  // Người dùng nhìn thấy ngay Nghĩa tiếng Việt, Phiên âm IPA, Loại từ mà không cần chờ mạng!
  const quickCached = translateCache.get(word);
  if (quickCached && !quickCached.not_found && !quickCached.untranslated) {
    renderThesaurusInitialFast(quickCached);
  } else {
    authFetch(`/api/translate?word=${encodeURIComponent(word)}`)
      .then(res => res.ok ? res.json() : null)
      .then(tData => {
        if (tData && !tData.not_found && !tData.untranslated && !fullThesaurusRendered && state.activeThesaurusWord === word && !thesaurusCache.has(cacheKey)) {
          translateCache.set(word, tData);
          renderThesaurusInitialFast(tData);
        }
      })
      .catch(() => {});
  }

  // Hủy request trước nếu đang chạy dở để chống race condition
  if (thesaurusAbortCtrl) {
    thesaurusAbortCtrl.abort();
  }
  thesaurusAbortCtrl = new AbortController();
  const signal = thesaurusAbortCtrl.signal;

  // Giới hạn tối đa 15 giây: Đóng vòng xoay nạp từ đồng nghĩa nếu quá lâu
  const safetyTimeout = setTimeout(() => {
    if (!fullThesaurusRendered && state.activeThesaurusWord === word) {
      const synGrid = document.getElementById('thesaurus-synonyms-grid');
      if (synGrid && synGrid.innerHTML.includes('animate-pulse')) {
        synGrid.innerHTML = `<div class="col-span-full py-6 text-center text-xs text-slate-400 dark:text-zinc-500 italic">Không có từ đồng nghĩa trực tiếp cho từ này.</div>`;
      }
      const antGrid = document.getElementById('thesaurus-antonyms-grid');
      if (antGrid && antGrid.innerHTML.includes('animate-pulse')) {
        antGrid.innerHTML = `<div class="col-span-full py-6 text-center text-xs text-slate-400 dark:text-zinc-500 italic">Không có từ trái nghĩa trực tiếp cho từ này.</div>`;
      }
      const synCount = document.getElementById('thesaurus-syn-count');
      const antCount = document.getElementById('thesaurus-ant-count');
      if (synCount && synCount.textContent === '...') synCount.textContent = '0 từ';
      if (antCount && antCount.textContent === '...') antCount.textContent = '0 từ';
    }
  }, 15000);

  try {
    let url = `/api/thesaurus?word=${encodeURIComponent(word)}`;
    if (context) {
      url += `&context=${encodeURIComponent(context)}`;
    }
    url += `&ai_provider=${encodeURIComponent(state.aiProvider)}`;
    if (state.aiModel) {
      url += `&ai_model=${encodeURIComponent(state.aiModel)}`;
    }

    const fetchHeaders = buildAiHeaders();

    const res = await authFetch(url, { signal, headers: fetchHeaders });
    clearTimeout(safetyTimeout);
    if (!res.ok) {
      throw new Error(`HTTP ${res.status}`);
    }

    const data = await res.json();
    fullThesaurusRendered = true;

    // Lưu cache client (chỉ lưu nếu có dữ liệu đồng nghĩa/trái nghĩa hoặc là kết quả not_found)
    if ((data.synonyms && data.synonyms.length > 0) || (data.antonyms && data.antonyms.length > 0) || data.not_found) {
      if (thesaurusCache.size >= THESAURUS_CACHE_MAX) {
        const firstKey = thesaurusCache.keys().next().value;
        thesaurusCache.delete(firstKey);
      }
      thesaurusCache.set(cacheKey, data);
    }

    if (state.activeThesaurusWord === word) {
      renderThesaurusResult(data);
    }

  } catch (err) {
    clearTimeout(safetyTimeout);
    if (err.name === 'AbortError') {
      return;
    }
    console.error('Error searching thesaurus:', err);
    // Nếu đã có dữ liệu nhanh từ điển 108K thì hiện nút thử lại ngay trong lưới từ
    const resultEl = document.getElementById('thesaurus-result-container');
    if (resultEl && !resultEl.classList.contains('hidden')) {
      const retryHtml = `
        <div class="col-span-full py-4 text-center space-y-2">
          <p class="text-xs text-rose-500 font-medium">Không thể tải danh sách (Lỗi kết nối)</p>
          <button type="button" onclick="searchThesaurus(decodeURIComponent('${encodeJsArg(word)}'), decodeURIComponent('${encodeJsArg(context)}'))" class="px-3 py-1.5 bg-indigo-50 dark:bg-zinc-800 hover:bg-indigo-100 dark:hover:bg-zinc-700 text-indigo-600 dark:text-indigo-400 text-xs font-bold rounded-lg transition cursor-pointer">
            Thử lại
          </button>
        </div>
      `;
      const synGrid = document.getElementById('thesaurus-synonyms-grid');
      if (synGrid) synGrid.innerHTML = retryHtml;
      const antGrid = document.getElementById('thesaurus-antonyms-grid');
      if (antGrid) antGrid.innerHTML = retryHtml;
      return;
    }
    showToast('Lỗi khi tra cứu từ vựng. Vui lòng thử lại.');
    const loadingEl = document.getElementById('thesaurus-loading-state');
    const emptyEl = document.getElementById('thesaurus-empty-state');
    const errorEl = document.getElementById('thesaurus-error-state');
    if (loadingEl) loadingEl.classList.add('hidden');
    if (emptyEl) emptyEl.classList.add('hidden');
    if (resultEl) resultEl.classList.add('hidden');
    if (errorEl) {
      errorEl.innerHTML = `
        <div class="p-8 text-center bg-rose-50/60 dark:bg-rose-950/20 border border-rose-200 dark:border-rose-900/40 rounded-3xl space-y-3 max-w-lg mx-auto">
          <div class="w-12 h-12 rounded-2xl bg-rose-100 dark:bg-rose-900/40 text-rose-600 dark:text-rose-400 flex items-center justify-center mx-auto">
            <i data-lucide="alert-circle" class="w-6 h-6"></i>
          </div>
          <h4 class="font-bold text-slate-800 dark:text-zinc-100">Không thể tra cứu từ "${escapeHtml(word)}"</h4>
          <p class="text-xs text-slate-500 dark:text-zinc-400">Đã xảy ra lỗi kết nối với máy chủ hoặc dịch vụ từ điển.</p>
          <button type="button" onclick="searchThesaurus(decodeURIComponent('${encodeJsArg(word)}'), decodeURIComponent('${encodeJsArg(context)}'))" class="px-4 py-2 bg-indigo-600 hover:bg-indigo-700 text-white text-xs font-bold rounded-xl shadow-sm transition cursor-pointer">Thử lại</button>
        </div>
      `;
      errorEl.classList.remove('hidden');
      refreshIcons(errorEl);
    }
  }
}

function updateThesaurusSavedState(isSaved) {
  const badge = document.getElementById('thesaurus-saved-badge');
  const btn = document.getElementById('thesaurus-btn-add-deck');
  if (!badge || !btn) return;

  btn.classList.remove('hidden', 'opacity-40', 'cursor-not-allowed', 'pointer-events-none');

  if (isSaved) {
    const wasSaved = badge.dataset.saved === 'true';
    badge.dataset.saved = 'true';
    badge.className = 'px-3 py-1 text-xs font-bold rounded-full bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 flex items-center space-x-1';
    badge.innerHTML = '<i data-lucide="check" class="w-3.5 h-3.5"></i><span>Đã lưu trong kho</span>';
    btn.disabled = true;
    btn.className = 'uiv-pill-btn w-full py-3.5 px-5 bg-emerald-600/90 text-white font-bold text-sm rounded-2xl cursor-default flex items-center justify-center space-x-2 border border-emerald-400/30';
    btn.innerHTML = '<i data-lucide="check" class="w-4 h-4"></i><span>Đã có trong Flashcards</span>';
    if (!wasSaved) {
      window.VocabUI?.triggerCelebrateBurst?.('#thesaurus-saved-badge');
    }
  } else {
    badge.dataset.saved = 'false';
    badge.className = 'px-3 py-1 text-xs font-bold rounded-full bg-slate-100 dark:bg-white/10 text-slate-600 dark:text-slate-300 border border-transparent dark:border-white/10';
    badge.textContent = 'Chưa lưu';
    btn.disabled = false;
    btn.className = 'uiv-cta-btn uiv-cta-btn--block w-full font-bold text-sm cursor-pointer';
    btn.innerHTML = '<span class="uiv-cta-label">+ Thêm vào Flashcards</span><span class="uiv-cta-icon"><i data-lucide="bookmark-plus" class="w-4 h-4"></i></span>';
  }
}

function renderThesaurusList(containerId, countId, items, type) {
  const container = document.getElementById(containerId);
  const countEl = document.getElementById(countId);
  if (!container) return;

  if (countEl) countEl.textContent = `${items.length} từ`;

  if (!items || items.length === 0) {
    container.innerHTML = `
      <div class="col-span-full py-8 text-center text-xs text-slate-400 dark:text-zinc-500 italic">
        ${type === 'synonym' ? 'Chưa tìm thấy từ đồng nghĩa phù hợp.' : 'Không có từ trái nghĩa trực tiếp cho từ này.'}
      </div>
    `;
    return;
  }

  container.innerHTML = items.map(it => {
    const wordEncoded = encodeURIComponent(it.word || '');
    let meaningClean = cleanVietnamese(it.meaning_vi || '');
    if (!meaningClean || meaningClean.toLowerCase().trim() === (it.word || '').toLowerCase().trim()) {
      meaningClean = 'Đang cập nhật';
    }
    const meaningEncoded = encodeURIComponent(meaningClean);
    const isSaved = it.is_saved;

    return `
      <div class="thesaurus-item-card uiv-glass-card uiv-tilt-card ${type === 'synonym' ? 'is-synonym' : 'is-antonym'} p-3 sm:p-3.5 rounded-2xl border border-slate-200/80 dark:border-zinc-800/80 bg-slate-50/80 dark:bg-zinc-900/70 hover:border-indigo-400/80 dark:hover:border-indigo-500/80 transition-all duration-150 group flex items-center justify-between space-x-2.5" data-word="${wordEncoded}" data-meaning="${meaningEncoded}">
        <div class="thesaurus-lookup-trigger flex-1 min-w-0 cursor-pointer" title="Nhấp để tra cứu tiếp từ '${escapeHtml(it.word)}'">
          <div class="flex items-center space-x-1.5">
            <span class="thesaurus-word-text font-bold text-sm sm:text-base text-slate-900 dark:text-white group-hover:text-indigo-600 dark:group-hover:text-indigo-400 transition truncate tracking-tight">${escapeHtml(it.word)}</span>
            ${it.pos ? `<span class="text-[10px] font-medium px-1.5 py-0.5 rounded-full bg-slate-100 dark:bg-zinc-700 text-slate-500 dark:text-zinc-400 ml-1.5">${escapeHtml(it.pos)}</span>` : ''}
            <span class="thesaurus-saved-indicator ${isSaved ? '' : 'hidden'} w-1.5 h-1.5 rounded-full bg-emerald-500 flex-shrink-0" title="Đã có trong kho"></span>
          </div>
          <p class="thesaurus-meaning-text text-xs text-slate-600 dark:text-zinc-300 line-clamp-2 mt-0.5 leading-snug font-normal">${escapeHtml(meaningClean)}</p>
        </div>
        <div class="flex items-center space-x-1 flex-shrink-0">
          <button type="button" class="thesaurus-btn-speak p-1.5 text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-300 rounded-lg hover:bg-white dark:hover:bg-zinc-800 transition cursor-pointer" title="Phát âm">
            <i data-lucide="volume-2" class="w-3.5 h-3.5"></i>
          </button>
          <button type="button" class="thesaurus-btn-save p-1.5 ${isSaved ? 'text-emerald-500 cursor-default' : 'text-slate-400 hover:text-emerald-600 dark:hover:text-emerald-400 cursor-pointer'} rounded-lg hover:bg-white dark:hover:bg-zinc-800 transition" title="${isSaved ? 'Đã lưu trong kho' : 'Thêm vào kho từ'}" ${isSaved ? 'disabled' : ''}>
            <i data-lucide="${isSaved ? 'check' : 'plus'}" class="w-3.5 h-3.5"></i>
          </button>
        </div>
      </div>
    `;
  }).join('');
}

async function saveCurrentThesaurusToDeck() {
  if (!state.thesaurusData) return;
  const d = state.thesaurusData;
  const btn = document.getElementById('thesaurus-btn-add-deck');
  if (btn && btn.disabled) return;

  if (btn) {
    btn.disabled = true;
    if (btn.classList.contains('uiv-cta-btn')) {
      btn.innerHTML = '<span class="uiv-cta-label">Đang lưu...</span><span class="uiv-cta-icon"><i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i></span>';
    } else {
      btn.innerHTML = '<i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i><span>Đang lưu...</span>';
    }
    refreshIcons(btn);
  }

  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word: d.word,
        meaning_vi: d.meaning_vi,
        ipa: d.ipa || `/${d.word}/`,
        pos: d.pos || 'vocabulary',
        example_sentence: d.example_sentence || `Example sentence for ${d.word}.`,
        cefr_level: d.cefr_level || 'B1'
      })
    });

    if (res.ok) {
      d.is_saved = true;
      updateThesaurusSavedState(true);
      await loadWords();
      await loadStats();
      if (typeof triggerConfetti === 'function') triggerConfetti();
      showToast(`Đã thêm "${d.word}" vào kho từ vựng và Flashcards!`);
      refreshIcons(document.getElementById('pane-thesaurus') || document);
    } else {
      updateThesaurusSavedState(false);
      refreshIcons(document.getElementById('pane-thesaurus') || document);
      showToast('Không thể lưu từ vựng');
    }
  } catch (err) {
    updateThesaurusSavedState(false);
    refreshIcons(document.getElementById('pane-thesaurus') || document);
    console.error('Error saving thesaurus word:', err);
    showToast('Lỗi kết nối khi lưu từ vựng');
  }
}

async function saveQuickThesaurusWord(btnEl, word, meaningVi, cardEl) {
  if (!word || (btnEl && btnEl.disabled)) return;

  if (btnEl) {
    btnEl.disabled = true;
    btnEl.innerHTML = '<i data-lucide="loader-2" class="w-3.5 h-3.5 animate-spin"></i>';
    refreshIcons(btnEl);
  }

  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word: word,
        meaning_vi: meaningVi || '',
        ipa: '',
        pos: '',
        example_sentence: '',
        cefr_level: ''
      })
    });

    if (res.ok) {
      const resData = await res.json();
      const savedWord = (resData && resData.word && resData.word.id) ? resData.word : {
        id: (resData && (resData.word_id || resData.id)) || Date.now(),
        word: word,
        meaning_vi: meaningVi || '',
        status: 'new'
      };
      if (btnEl) {
        btnEl.className = 'thesaurus-btn-save p-1.5 text-emerald-500 rounded-lg hover:bg-white dark:hover:bg-zinc-800 transition cursor-default';
        btnEl.title = 'Đã có trong kho';
        btnEl.innerHTML = '<i data-lucide="check" class="w-3.5 h-3.5"></i>';
        btnEl.disabled = true;
      }
      if (cardEl) {
        const dot = cardEl.querySelector('.thesaurus-saved-indicator');
        if (dot) dot.classList.remove('hidden');
      }
      // Đồng bộ vào state.thesaurusData
      if (state.thesaurusData) {
        const wl = word.toLowerCase();
        if (state.thesaurusData.synonyms) {
          state.thesaurusData.synonyms.forEach(s => {
            if (s.word.toLowerCase() === wl) s.is_saved = true;
          });
        }
        if (state.thesaurusData.antonyms) {
          state.thesaurusData.antonyms.forEach(a => {
            if (a.word.toLowerCase() === wl) a.is_saved = true;
          });
        }
      }
      refreshIcons(btnEl || cardEl || document);
      // Cập nhật state cục bộ có ID hợp lệ để tránh HTTP 422 khi xóa/đánh giá
      if (state.words && Array.isArray(state.words)) {
        state.words.push(savedWord);
      }
      loadStats();
      showToast(`Đã lưu "${word}" vào kho từ vựng!`);
    } else {
      if (btnEl) {
        btnEl.disabled = false;
        btnEl.innerHTML = '<i data-lucide="plus" class="w-3.5 h-3.5"></i>';
        refreshIcons(btnEl);
      }
      showToast(`Không thể lưu từ "${word}"`);
    }
  } catch (err) {
    if (btnEl) {
      btnEl.disabled = false;
      btnEl.innerHTML = '<i data-lucide="plus" class="w-3.5 h-3.5"></i>';
      refreshIcons(btnEl);
    }
    console.error('Error saving quick thesaurus word:', err);
    showToast('Lỗi kết nối khi lưu từ');
  }
}

// ==========================================
// 7. INTERACTIVE DOCUMENT READER MODE
// ==========================================
let isReaderDelegated = false;
function setupReaderDelegation() {
  if (isReaderDelegated) return;
  const container = document.getElementById('reader-text-container');
  if (!container) return;

  container.addEventListener('click', (e) => {
    const speakBtn = e.target.closest('.reader-speak-btn');
    if (speakBtn) {
      const word = speakBtn.dataset.word;
      if (word) speakText(word);
      return;
    }

    const wordEl = e.target.closest('.reader-word');
    if (wordEl) {
      const rawWord = wordEl.getAttribute('data-word') || wordEl.textContent;
      const sentence = wordEl.getAttribute('data-sentence')
        || wordEl.closest('[data-sentence]')?.getAttribute('data-sentence')
        || '';
      const cleanWord = normalizeLookupWord(rawWord);
      if (cleanWord) lookupWord(cleanWord, sentence);
    }
  });

  isReaderDelegated = true;
}

let readerAbortCtrl = null;

async function loadReaderDoc(docId) {
  const deleteBtn = document.getElementById('btn-delete-doc');
  if (!docId) {
    if (readerAbortCtrl) {
      readerAbortCtrl.abort();
      readerAbortCtrl = null;
    }
    if (deleteBtn) deleteBtn.disabled = true;
    state.currentDoc = null;
    document.getElementById('reader-text-container').innerHTML = '<p class="text-slate-400 dark:text-zinc-500 italic text-center py-20">Vui lòng chọn hoặc tải lên một tài liệu PDF/Word để bắt đầu đọc tương tác.</p>';
    return;
  }
  if (deleteBtn) deleteBtn.disabled = false;
  const container = document.getElementById('reader-text-container');
  container.innerHTML = `
    <div class="flex flex-col items-center justify-center py-20 space-y-3">
      <div class="w-8 h-8 border-4 border-indigo-200 dark:border-zinc-700 border-t-indigo-600 rounded-full animate-spin"></div>
      <p class="text-sm font-medium text-slate-500 dark:text-zinc-400">Đang tải và chuẩn bị nội dung văn bản...</p>
    </div>
  `;

  setupReaderDelegation();

  if (readerAbortCtrl) {
    readerAbortCtrl.abort();
  }
  readerAbortCtrl = new AbortController();
  const signal = readerAbortCtrl.signal;

  try {
    const res = await authFetch(`/api/documents/${docId}`, { signal });
    if (!res.ok) throw new Error('Không thể tải tài liệu');
    const doc = await res.json();
    state.currentDoc = doc;

    const savedWordSet = new Set((state.words || []).map(sw => sw.word.toLowerCase()));
    const rawLines = (doc.text_content || '').split('\n').map(l => l.trim()).filter(l => l.length > 0);

    const VN_DIACRITICS = /[àáảãạăắằẳẵặâấầẩẫậđèéẻẽẹêếềểễệìíỉĩịòóỏõọôốồổỗộơớờởỡợùúủũụưứừửữựỳýỷỹỵ]/i;
    const IPA_LINE_REGEX = /^([a-zA-Z\s\-\(\)\'\.]+?)\s+(adj|v|n|adv|prep|conj|pron|phr|phrase|verb phrase|noun phrase|adjective phrase|adverb phrase)?\s*(\/[^\/\n]+\/)\s*(.*)$/i;

    let html = '';
    let tableRows = [];

    const flushTable = () => {
      if (tableRows.length === 0) return '';
      let tbl = `
        <div class="overflow-x-auto rounded-2xl border border-slate-200 dark:border-zinc-800 shadow-sm mb-6 bg-white dark:bg-zinc-950/60">
          <table class="w-full text-left border-collapse text-sm">
            <thead class="bg-slate-100/90 dark:bg-zinc-900 border-b border-slate-200 dark:border-zinc-800 text-[11px] font-bold text-slate-500 dark:text-zinc-400 uppercase tracking-wider">
              <tr>
                <th class="py-2.5 px-3.5">Từ vựng</th>
                <th class="py-2.5 px-2">Loại từ</th>
                <th class="py-2.5 px-3 font-mono">Phiên âm</th>
                <th class="py-2.5 px-3.5">Dịch nghĩa</th>
                <th class="py-2.5 px-2 text-center w-12">Phát âm</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-slate-100 dark:divide-zinc-800/60">
      `;
      tableRows.forEach(row => {
        const cleanW = row.word.toLowerCase();
        const isSaved = savedWordSet.has(cleanW);
        const savedClass = isSaved ? 'is-saved' : '';
        const displaySentence = row.sentence || `${row.word}: ${row.meaning}`;
        tbl += `
          <tr class="hover:bg-slate-50/80 dark:hover:bg-zinc-800/60 transition" data-sentence="${escapeHtml(displaySentence)}">
            <td class="py-2 px-3.5 font-semibold text-slate-800 dark:text-zinc-100">
              <span class="reader-word ${savedClass} cursor-pointer" data-word="${escapeHtml(row.word)}">${escapeHtml(row.word)}</span>
            </td>
            <td class="py-2 px-2">
              <span class="px-1.5 py-0.5 text-[11px] rounded bg-slate-100 dark:bg-zinc-800 text-slate-500 dark:text-zinc-400 font-mono">${escapeHtml(row.pos || '-')}</span>
            </td>
            <td class="py-2 px-3 font-mono text-xs text-slate-500 dark:text-zinc-400">${escapeHtml(row.ipa || '')}</td>
            <td class="py-2 px-3.5 text-slate-700 dark:text-zinc-300 font-normal">${escapeHtml(row.meaning || '')}</td>
            <td class="py-2 px-2 text-center">
              <button type="button" class="reader-speak-btn p-1 text-slate-400 hover:text-indigo-600 dark:hover:text-indigo-400 transition cursor-pointer" data-word="${escapeHtml(row.word)}" title="Nghe phát âm">
                <i data-lucide="volume-2" class="w-4 h-4 inline"></i>
              </button>
            </td>
          </tr>
        `;
      });
      tbl += `
            </tbody>
          </table>
        </div>
      `;
      tableRows = [];
      return tbl;
    };

    const renderLineChunk = (startIdx, endIdx) => {
      let chunkHtml = '';
      for (let i = startIdx; i < endIdx; i++) {
        const line = rawLines[i];

        // Format 1: Bảng phân cách bằng dấu pipe |
        if (line.includes('|')) {
          const parts = line.split('|').map(p => p.trim());
          const headerTest = parts[0].toLowerCase();
          if (headerTest.includes('từ vựng') || headerTest.includes('từvựng') || headerTest === 'word') {
            continue;
          }
          if (parts.length >= 2) {
            tableRows.push({
              word: parts[0],
              pos: parts[1] || '',
              ipa: parts[2] || '',
              meaning: parts[3] || '',
              sentence: parts[4] || ''
            });
            continue;
          }
        }

        // Format 2: Danh sách từ có kèm phiên âm /.../
        const ipaMatch = line.match(IPA_LINE_REGEX);
        if (ipaMatch) {
          tableRows.push({
            word: ipaMatch[1].trim(),
            pos: ipaMatch[2] ? ipaMatch[2].trim() : '',
            ipa: ipaMatch[3].trim(),
            meaning: ipaMatch[4] ? ipaMatch[4].trim() : ''
          });
          continue;
        }

        if (tableRows.length > 0) {
          chunkHtml += flushTable();
        }

        if (line.length < 60 && (line.toUpperCase() === line || line.startsWith('Chủ đề') || line.startsWith('Topic') || line.startsWith('Unit') || line.startsWith('Phần'))) {
          chunkHtml += `<h4 class="font-bold text-slate-800 dark:text-zinc-100 mt-5 mb-2.5 text-xs sm:text-sm tracking-wide uppercase border-b border-slate-200 dark:border-zinc-800 pb-1">${escapeHtml(line)}</h4>`;
          continue;
        }

        if (/^(từ\s*vựng|loại\s*từ|phiên\s*âm|dịch\s*nghĩa)/i.test(line)) {
          continue;
        }

        const parts = line.split(/(\/[^\/\n]+\/)/g);
        let lineHtml = '';
        for (let pIdx = 0; pIdx < parts.length; pIdx++) {
          const part = parts[pIdx];
          if (pIdx % 2 === 1) {
            lineHtml += `<span class="font-mono text-xs text-slate-400 dark:text-zinc-500">${escapeHtml(part)}</span>`;
          } else {
            const tokens = part.split(/(\b[a-zA-Z]+(?:[-'][a-zA-Z]+)*\b)/g);
            tokens.forEach(tok => {
              if (/^[a-zA-Z]+(?:['-][a-zA-Z]+)*$/.test(tok) && tok.length >= 2 && !VN_DIACRITICS.test(tok)) {
                const clean = tok.toLowerCase();
                const isSaved = savedWordSet.has(clean);
                const savedClass = isSaved ? 'is-saved' : '';
                lineHtml += `<span class="reader-word ${savedClass} cursor-pointer" data-word="${escapeHtml(tok)}">${escapeHtml(tok)}</span>`;
              } else {
                lineHtml += escapeHtml(tok);
              }
            });
          }
        }
        chunkHtml += `<p class="mb-3 leading-relaxed text-slate-700 dark:text-zinc-300" data-sentence="${escapeHtml(line)}">${lineHtml}</p>`;
      }
      if (tableRows.length > 0) {
        chunkHtml += flushTable();
      }
      return chunkHtml;
    };

    const CHUNK_LINES = 120;
    const firstEnd = Math.min(CHUNK_LINES, rawLines.length);
    html = renderLineChunk(0, firstEnd);

    container.innerHTML = html || '<p class="text-slate-400 dark:text-zinc-500 italic text-center py-20">Tài liệu không có nội dung hiển thị.</p>';
    refreshIcons(container);

    if (firstEnd < rawLines.length) {
      let cursor = firstEnd;
      const appendNextChunk = () => {
        if (signal.aborted) return;
        const nextEnd = Math.min(cursor + CHUNK_LINES, rawLines.length);
        const chunkHtml = renderLineChunk(cursor, nextEnd);
        if (chunkHtml) {
          const wrapper = document.createElement('div');
          wrapper.innerHTML = chunkHtml;
          container.appendChild(wrapper);
          refreshIcons(wrapper);
        }
        cursor = nextEnd;
        if (cursor < rawLines.length && !signal.aborted) {
          window.requestAnimationFrame(appendNextChunk);
        }
      };
      window.requestAnimationFrame(appendNextChunk);
    }
  } catch (err) {
    if (err.name === 'AbortError') return;
    container.innerHTML = `
      <div class="p-6 rounded-2xl bg-rose-50 dark:bg-rose-950/30 border border-rose-200 dark:border-rose-900/50 text-center my-8 max-w-md mx-auto space-y-2">
        <p class="text-rose-600 dark:text-rose-400 font-semibold">Lỗi: ${escapeHtml(err.message || 'Không thể tải tài liệu')}</p>
        <button onclick="loadReaderDoc(${parseInt(docId, 10)})" class="px-4 py-1.5 bg-rose-600 hover:bg-rose-700 text-white rounded-xl text-xs font-bold transition cursor-pointer">Thử lại</button>
      </div>
    `;
  }
}

async function deleteCurrentDocument() {
  if (!state.currentDoc) {
    showToast('Vui lòng chọn tài liệu cần xóa.');
    return;
  }
  const filename = state.currentDoc.filename;
  const confirmed = confirm(`Bạn có chắc chắn muốn xóa tài liệu "${filename}" khỏi Trình đọc?\n\nLưu ý: Thao tác này chỉ xóa tài liệu; các từ vựng đã trích xuất vẫn được giữ trong sổ tay cá nhân.`);
  if (!confirmed) return;

  try {
    const res = await authFetch(`/api/documents/${state.currentDoc.id}`, { method: 'DELETE' });
    if (res.ok) {
      showToast(`Đã xóa tài liệu "${filename}"`);
      state.currentDoc = null;
      const deleteBtn = document.getElementById('btn-delete-doc');
      if (deleteBtn) deleteBtn.disabled = true;
      document.getElementById('reader-text-container').innerHTML = '<p class="text-slate-400 dark:text-zinc-500 italic text-center py-20">Tài liệu đã được xóa. Vui lòng chọn tài liệu khác hoặc tải file mới.</p>';
      
      // Reset lookup panel
      document.getElementById('lookup-word').textContent = '...';
      document.getElementById('lookup-ipa').textContent = '/.../';
      document.getElementById('lookup-meaning').textContent = 'Click vào một từ trong văn bản để xem nghĩa';
      document.getElementById('lookup-sentence').textContent = '...';
      document.getElementById('lookup-badge').textContent = 'Sẵn sàng';
      document.getElementById('lookup-badge').className = 'px-2 py-0.5 text-[10px] font-bold rounded-full bg-slate-200 dark:bg-zinc-800 text-slate-600 dark:text-zinc-300';
      document.getElementById('lookup-save-btn').disabled = true;

      await loadDocuments();
      await loadWords();
      await loadStats();
    } else {
      showToast('Lỗi khi xóa tài liệu');
    }
  } catch (err) {
    console.error(err);
    showToast('Lỗi kết nối máy chủ');
  }
}

async function clearAllDocuments() {
  const select = document.getElementById('reader-doc-select');
  const count = select ? select.options.length - 1 : 0;
  if (count <= 0) {
    showToast('Không có tài liệu nào để xóa.');
    return;
  }
  const confirmed = confirm(`⚠️ CẢNH BÁO: Bạn có chắc chắn muốn xóa TOÀN BỘ ${count} tài liệu đã tải lên trong hệ thống?\n\nThao tác này không thể hoàn tác!`);
  if (!confirmed) return;

  try {
    const res = await authFetch('/api/documents', { method: 'DELETE' });
    if (res.ok) {
      state.currentDoc = null;
      const deleteBtn = document.getElementById('btn-delete-doc');
      if (deleteBtn) deleteBtn.disabled = true;
      document.getElementById('reader-text-container').innerHTML = '<p class="text-slate-400 dark:text-zinc-500 italic text-center py-20">Đã xóa sạch tất cả tài liệu. Hãy tải tài liệu mới để bắt đầu học.</p>';
      await loadDocuments();
      await loadStats();
      showToast('🗑️ Đã xóa sạch toàn bộ tài liệu đã tải lên!');
    } else if (res.status === 401 || res.status === 403) {
      showToast(`🔒 Bị từ chối (HTTP ${res.status}): Máy chủ đang bật bảo vệ ADMIN_API_KEY nên không thể xóa toàn bộ tài liệu từ trình duyệt.`);
    } else {
      showToast('Lỗi khi xóa tài liệu');
    }
  } catch (err) {
    console.error(err);
    showToast('Lỗi kết nối máy chủ');
  }
}

async function lookupWord(word, contextSentence = '') {
  const cleanWord = normalizeLookupWord(word);
  if (!cleanWord) return;
  state.activeLookupWord = cleanWord;

  // Phát âm ngay lập tức trong sự kiện click của người dùng để bảo toàn User Gesture token
  speakText(cleanWord);

  document.getElementById('lookup-word').textContent = cleanWord;
  document.getElementById('lookup-badge').textContent = 'Đang tra cứu...';
  document.getElementById('lookup-badge').className = 'px-2 py-0.5 text-[10px] font-bold rounded-full bg-slate-200 dark:bg-zinc-800 text-slate-600 dark:text-zinc-300';

  // Xác định câu ngữ cảnh
  let ctx = (contextSentence || '').trim();
  if (!ctx && state.currentDoc && state.currentDoc.text_content) {
    const lines = state.currentDoc.text_content.split('\n');
    const matchedLine = lines.find(l => new RegExp(`\\b${escapeRegex(cleanWord)}\\b`, 'i').test(l));
    if (matchedLine) {
      ctx = matchedLine.replace(/\|/g, ' - ').trim();
    }
  }
  if (!ctx) ctx = `The word "${cleanWord}" was found in the text.`;
  document.getElementById('lookup-sentence').textContent = ctx;
  state.activeLookupContext = ctx;

  // Kiểm tra xem từ đã lưu trong kho hay chưa
  const saved = (state.words || []).find(w => w.word.toLowerCase() === cleanWord.toLowerCase());
  if (saved) {
    document.getElementById('lookup-ipa').textContent = saved.ipa || `/${cleanWord}/`;
    document.getElementById('lookup-meaning').textContent = cleanVietnamese(saved.meaning_vi);
    if (saved.example_sentence && saved.example_sentence !== 'Trong bài đọc') {
      document.getElementById('lookup-sentence').textContent = saved.example_sentence;
    }
    document.getElementById('lookup-badge').textContent = 'Đã lưu';
    document.getElementById('lookup-badge').className = 'px-2 py-0.5 text-[10px] font-bold rounded-full bg-emerald-100 text-emerald-700 dark:bg-emerald-950/60 dark:text-emerald-300';
    document.getElementById('lookup-save-btn').disabled = true;
    document.getElementById('lookup-save-btn').innerHTML = '<i data-lucide="check" class="w-4 h-4 mr-1"></i><span>Đã có trong kho</span>';
  } else {
    // Chưa lưu: tra nghĩa động qua cơ chế Zero-Fail Resilient Cascade
    document.getElementById('lookup-ipa').textContent = `/${cleanWord}/`;
    document.getElementById('lookup-badge').textContent = 'Chưa lưu';
    document.getElementById('lookup-badge').className = 'px-2 py-0.5 text-[10px] font-bold rounded-full bg-amber-100 text-amber-700 dark:bg-amber-950/60 dark:text-amber-300';
    
    const saveBtn = document.getElementById('lookup-save-btn');
    saveBtn.disabled = true;
    saveBtn.innerHTML = '<i data-lucide="bookmark-plus" class="w-4 h-4 mr-1"></i><span>+ Thêm vào danh sách học</span>';

    const cacheKey = cleanWord.toLowerCase();

    // 1. Kiểm tra cache client translateCache
    if (translateCache.has(cacheKey)) {
      const cached = translateCache.get(cacheKey);
      if (cached && !cached.untranslated && !cached.not_found && cached.meaning_vi && cached.meaning_vi.toLowerCase().trim() !== cleanWord.toLowerCase()) {
        document.getElementById('lookup-meaning').textContent = cleanVietnamese(cached.meaning_vi);
        if (cached.ipa) document.getElementById('lookup-ipa').textContent = cached.ipa;
        saveBtn.disabled = false;
        refreshIcons(saveBtn);
        return;
      }
    }

    document.getElementById('lookup-meaning').textContent = 'Đang tra từ điển...';

    // Hàm kiểm tra nghĩa tiếng Việt hợp lệ
    const isValidMeaning = (m, obj = null) => {
      if (!m) return false;
      if (obj && (obj.untranslated || obj.not_found)) return false;
      const s = String(m).trim().toLowerCase();
      if (!s || s === cleanWord.toLowerCase()) return false;
      if (s.startsWith('(từ riêng') || s.startsWith('(chưa có') || s.startsWith('(lỗi') || s.startsWith('(không tìm thấy') || s.includes('chưa có bản dịch') || s.includes('không tìm thấy bản dịch') || s.includes('không tìm thấy từ')) return false;
      return true;
    };

    const { signal, seq } = beginAsyncFlow('lookupWord');
    let resolvedData = null;

    try {
      // 2. Tra trực tiếp /api/translate
      const transRes = await authFetch(`/api/translate?word=${encodeURIComponent(cleanWord)}`, { signal });
      if (transRes.ok) {
        const transData = await transRes.json();
        if (isValidMeaning(transData.meaning_vi, transData)) {
          resolvedData = transData;
        }
      }

      // 3. Fallback Lemmatization: Thử các gốc từ nếu từ phái sinh (-ly, -ed, -ing, -s, -ment, irregulars)
      if (!resolvedData && isFlowCurrent('lookupWord', seq)) {
        const lemmas = getEnglishLemmaCandidates(cleanWord);
        for (const lemma of lemmas) {
          if (!isFlowCurrent('lookupWord', seq)) return;
          try {
            const lemmaRes = await authFetch(`/api/translate?word=${encodeURIComponent(lemma)}`, { signal });
            if (lemmaRes.ok) {
              const lemmaData = await lemmaRes.json();
              if (isValidMeaning(lemmaData.meaning_vi, lemmaData)) {
                resolvedData = {
                  word: cleanWord,
                  ipa: lemmaData.ipa || `/${cleanWord}/`,
                  meaning_vi: lemmaData.meaning_vi,
                  pos: lemmaData.pos || 'word',
                  cefr_level: lemmaData.cefr_level || 'B1'
                };
                break;
              }
            }
          } catch (le) {
            if (le && le.name === 'AbortError') return;
          }
        }
      }

      // 4. Fallback Smart Translate: Gọi POST /api/translate-smart
      if (!resolvedData && isFlowCurrent('lookupWord', seq)) {
        try {
          const smartRes = await authFetch('/api/translate-smart', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ text: cleanWord, source_lang: 'en', target_lang: 'vi' }),
            signal
          });
          if (smartRes.ok) {
            const smartData = await smartRes.json();
            const textVi = smartData.translated_text || smartData.translation || '';
            if (isValidMeaning(textVi, smartData)) {
              resolvedData = {
                word: cleanWord,
                ipa: `/${cleanWord}/`,
                meaning_vi: textVi,
                pos: 'vocabulary',
                cefr_level: 'B1'
              };
            }
          }
        } catch (se) {
          if (se && se.name === 'AbortError') return;
        }
      }

      // 5. Fallback Thesaurus: Tra nghĩa từ thesaurus nếu có
      if (!resolvedData && isFlowCurrent('lookupWord', seq)) {
        try {
          const theoRes = await authFetch(`/api/thesaurus?word=${encodeURIComponent(cleanWord)}`, { signal });
          if (theoRes.ok) {
            const theoData = await theoRes.json();
            if (isValidMeaning(theoData.meaning_vi, theoData)) {
              resolvedData = {
                word: cleanWord,
                ipa: theoData.ipa || `/${cleanWord}/`,
                meaning_vi: theoData.meaning_vi,
                pos: theoData.pos || 'vocabulary',
                cefr_level: theoData.cefr_level || 'B1'
              };
            }
          }
        } catch (te) {
          if (te && te.name === 'AbortError') return;
        }
      }

    } catch (e) {
      if (e && e.name === 'AbortError') return;
      console.warn('Network error in lookupWord:', e);
    }

    if (!isFlowCurrent('lookupWord', seq)) return;

    // Hiển thị kết quả tra cứu
    if (state.activeLookupWord === cleanWord) {
      if (resolvedData && isValidMeaning(resolvedData.meaning_vi, resolvedData)) {
        // Lưu vào translateCache
        if (translateCache.size >= 1000) {
          const oldestKey = translateCache.keys().next().value;
          translateCache.delete(oldestKey);
        }
        translateCache.set(cacheKey, resolvedData);

        document.getElementById('lookup-meaning').textContent = cleanVietnamese(resolvedData.meaning_vi);
        if (resolvedData.ipa) document.getElementById('lookup-ipa').textContent = resolvedData.ipa;
        saveBtn.disabled = false;
      } else {
        // Không tìm thấy trong từ điển
        document.getElementById('lookup-meaning').textContent = 'Không tìm thấy từ này trong từ điển';
        document.getElementById('lookup-ipa').textContent = `/${cleanWord}/`;
        saveBtn.disabled = true;
      }
    }
  }

  refreshIcons(document.getElementById('pane-reader'));
}

function speakLookupWord() {
  if (state.activeLookupWord) {
    speakText(state.activeLookupWord);
  }
}

function speakLookupSentence() {
  const sentenceEl = document.getElementById('lookup-sentence');
  if (sentenceEl && sentenceEl.textContent && sentenceEl.textContent !== '...') {
    // Nếu câu chứa nhiều cột phân cách, chỉ lấy phần câu/từ tiếng Anh thích hợp hoặc đọc toàn bộ
    const text = sentenceEl.textContent.trim();
    speakText(text);
  }
}

async function saveLookupWordToStudy() {
  if (!state.activeLookupWord) return;
  const saveBtn = document.getElementById('lookup-save-btn');
  if (saveBtn && saveBtn.disabled) return;
  const word = state.activeLookupWord;
  const meaning = document.getElementById('lookup-meaning').textContent;
  const ipa = document.getElementById('lookup-ipa').textContent;
  const sentence = document.getElementById('lookup-sentence').textContent;

  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word,
        meaning_vi: meaning,
        ipa,
        pos: 'word',
        example_sentence: sentence
      })
    });
    if (res.ok) {
      showToast(`Đã thêm "${word}" vào kho từ vựng`);
      await loadWords();
      await loadStats();

      // Cập nhật ngay lập tức highlight xanh (.is-saved) trên bài đọc
      document.querySelectorAll('#reader-text-container .reader-word').forEach(el => {
        const w = el.getAttribute('data-word') || el.textContent;
        if (w && w.trim().toLowerCase() === word.trim().toLowerCase()) {
          el.classList.add('is-saved');
        }
      });

      // Xóa cache thesaurus để trạng thái is_saved được làm mới
      thesaurusCache.clear();
      lookupWord(word, sentence); // refresh card state
    }
  } catch (err) {
    showToast('Lỗi khi lưu từ');
  }
}

// ==========================================
// 7. VOCABULARY MANAGEMENT TABLE (TỐI ƯU HÓA HIỆU NĂNG CHO HÀNG NGHÌN TỪ)
// ==========================================
let vocabTablePage = 1;
let vocabTablePageSize = 50;
let vocabDebounceTimer = null;

function debounceFilterVocabTable() {
  clearTimeout(vocabDebounceTimer);
  vocabDebounceTimer = setTimeout(() => {
    vocabTablePage = 1;
    renderVocabTable();
  }, 180);
}

function filterVocabTable() {
  vocabTablePage = 1;
  window.VocabUI?.syncVocabFilterTabs?.(document.getElementById('vocab-filter-status')?.value || 'all');
  renderVocabTable();
}

function changeVocabPageSize(newSize) {
  vocabTablePageSize = parseInt(newSize) || 50;
  vocabTablePage = 1;
  renderVocabTable();
}

function changeVocabPage(action) {
  const search = (document.getElementById('vocab-search-input')?.value || '').toLowerCase();
  const statusFilter = document.getElementById('vocab-filter-status')?.value || 'all';

  const filtered = (state.words || []).filter(w => {
    const matchesSearch = !search || w.word.toLowerCase().includes(search) || w.meaning_vi.toLowerCase().includes(search);
    const matchesStatus = (statusFilter === 'all') || (w.status === statusFilter);
    return matchesSearch && matchesStatus;
  });

  const totalPages = Math.max(1, Math.ceil(filtered.length / vocabTablePageSize));
  if (action === 'first') vocabTablePage = 1;
  else if (action === 'prev') vocabTablePage = Math.max(1, vocabTablePage - 1);
  else if (action === 'next') vocabTablePage = Math.min(totalPages, vocabTablePage + 1);
  else if (action === 'last') vocabTablePage = totalPages;

  renderVocabTable();
}

function renderVocabTable() {
  window.VocabUI?.syncVocabFilterTabs?.(document.getElementById('vocab-filter-status')?.value || 'all');
  const tbody = document.getElementById('vocab-table-body');
  if (!tbody) return;

  const search = (document.getElementById('vocab-search-input')?.value || '').toLowerCase();
  const statusFilter = document.getElementById('vocab-filter-status')?.value || 'all';

  // Lọc từ vựng trong bộ nhớ cực nhanh
  const filtered = (state.words || []).filter(w => {
    const matchesSearch = !search || w.word.toLowerCase().includes(search) || w.meaning_vi.toLowerCase().includes(search);
    const matchesStatus = (statusFilter === 'all') || (w.status === statusFilter);
    return matchesSearch && matchesStatus;
  });

  const totalItems = filtered.length;
  const totalPages = Math.max(1, Math.ceil(totalItems / vocabTablePageSize));
  if (vocabTablePage > totalPages) vocabTablePage = totalPages;
  if (vocabTablePage < 1) vocabTablePage = 1;

  // Cập nhật thông tin phân trang
  const startIdx = (vocabTablePage - 1) * vocabTablePageSize;
  const endIdx = Math.min(startIdx + vocabTablePageSize, totalItems);

  const pageInfo = document.getElementById('vocab-page-info');
  if (pageInfo) {
    if (totalItems === 0) {
      pageInfo.textContent = '0 từ vựng';
    } else {
      pageInfo.textContent = `Đang hiển thị ${startIdx + 1} - ${endIdx} trên tổng số ${totalItems} từ`;
    }
  }

  const pageCurrent = document.getElementById('vocab-page-current');
  if (pageCurrent) {
    pageCurrent.textContent = `Trang ${vocabTablePage} / ${totalPages}`;
  }

  const btnFirst = document.getElementById('btn-page-first');
  const btnPrev = document.getElementById('btn-page-prev');
  const btnNext = document.getElementById('btn-page-next');
  const btnLast = document.getElementById('btn-page-last');

  if (btnFirst) btnFirst.disabled = (vocabTablePage <= 1);
  if (btnPrev) btnPrev.disabled = (vocabTablePage <= 1);
  if (btnNext) btnNext.disabled = (vocabTablePage >= totalPages);
  if (btnLast) btnLast.disabled = (vocabTablePage >= totalPages);

  if (totalItems === 0) {
    tbody.innerHTML = `<tr><td colspan="7" class="py-8 text-center text-slate-400">Không tìm thấy từ vựng nào</td></tr>`;
    return;
  }

  // CHỈ RENDER 50 TỪ CỦA TRANG HIỆN TẠI (Giảm từ 25.000 phần tử DOM xuống còn vài chục phần tử)
  const pageItems = filtered.slice(startIdx, endIdx);

  tbody.innerHTML = pageItems.map(w => {
    let statusBadge = '<span class="px-2 py-0.5 text-xs font-semibold rounded-full bg-slate-100 text-slate-600">Mới</span>';
    if (w.status === 'learning') statusBadge = '<span class="px-2 py-0.5 text-xs font-semibold rounded-full bg-indigo-50 text-indigo-700">Đang học</span>';
    if (w.status === 'mastered') statusBadge = '<span class="px-2 py-0.5 text-xs font-semibold rounded-full bg-emerald-50 text-emerald-700">Thành thạo</span>';

    const rawWord = decodeHtmlEntities(w.word || '');
    const cleanIpa = decodeHtmlEntities(w.ipa || '') || `/${rawWord}/`;
    const cleanCefr = decodeHtmlEntities(w.cefr_level || 'B1');
    return `
      <tr class="hover:bg-slate-50/80 dark:hover:bg-zinc-800/60 transition">
        <td class="py-3 px-4 font-bold text-slate-900 dark:text-zinc-100 flex items-center space-x-2">
          <button data-word="${escapeHtml(rawWord)}" onclick="speakText(this.getAttribute('data-word'))" class="text-indigo-600 hover:text-indigo-800 dark:text-indigo-400 p-1 cursor-pointer" title="Phát âm">
            <i data-lucide="volume-2" class="w-4 h-4"></i>
          </button>
          <span>${escapeHtml(rawWord)}</span>
        </td>
        <td class="py-3 px-4 text-slate-400 font-mono text-xs">${escapeHtml(cleanIpa)}</td>
        <td class="py-3 px-4 font-medium text-slate-800 dark:text-zinc-200">${escapeHtml(cleanVietnamese(w.meaning_vi))}</td>
        <td class="py-3 px-4"><span class="px-2 py-0.5 text-[10px] font-bold rounded bg-slate-100 dark:bg-zinc-800 text-slate-600 dark:text-zinc-300">${escapeHtml(cleanCefr)}</span></td>
        <td class="py-3 px-4">${statusBadge}</td>
        <td class="py-3 px-4 text-xs text-slate-500 dark:text-zinc-400">${parseInt(w.repetitions, 10) || 0} lần (${parseInt(w.interval, 10) || 1} ngày)</td>
        <td class="py-3 px-4 text-right">
          <button onclick="deleteWord(${parseInt(w.id, 10)})" class="text-rose-500 hover:text-rose-700 p-1 rounded hover:bg-rose-50 dark:hover:bg-rose-950/40 transition cursor-pointer" title="Xóa từ này">
            <i data-lucide="trash-2" class="w-4 h-4"></i>
          </button>
        </td>
      </tr>
    `;
  }).join('');

  // Chỉ scan icon bên trong bảng và thanh phân trang thay vì toàn bộ trang web
  refreshIcons(document.getElementById('pane-manage') || document);
}

async function deleteWord(wordId) {
  if (!confirm('Bạn có chắc chắn muốn xóa từ vựng này khỏi kho?')) return;
  try {
    const res = await authFetch(`/api/words/${wordId}`, { method: 'DELETE' });
    if (res.ok) {
      showToast('Đã xóa từ vựng');
      thesaurusCache.clear();
      state.words = state.words.filter(w => w.id !== wordId);
      state.dueWords = (state.dueWords || []).filter(w => w.id !== wordId);
      if (state.currentCardIndex >= state.words.length) {
        state.currentCardIndex = Math.max(0, state.words.length - 1);
      }
      if (state.srsIndex >= (state.dueWords.length || 0)) {
        state.srsIndex = Math.max(0, (state.dueWords.length || 0) - 1);
      }
      renderVocabTable();
      renderFlashcard();
      renderSrsCard();
      loadStats();
    } else if (res.status === 401 || res.status === 403) {
      showToast(`🔒 Bị từ chối (HTTP ${res.status}): Máy chủ đang bật bảo vệ ADMIN_API_KEY nên không thể xóa từ vựng từ trình duyệt.`);
    } else {
      showToast('Có lỗi xảy ra khi xóa từ vựng');
    }
  } catch (err) {
    showToast('Lỗi khi xóa từ');
  }
}

async function clearAllWords() {
  let count = (state.words || []).length;
  try {
    const statsRes = await authFetch('/api/stats');
    if (statsRes.ok) {
      const stats = await statsRes.json();
      count = Number(stats.total_words ?? stats.total ?? count) || 0;
    }
  } catch (err) {
    console.warn('Could not fetch global stats before clearing words:', err);
  }
  if (count <= 0) {
    showToast('Kho từ vựng hiện đang trống.');
    return;
  }
  const confirmed = confirm(`⚠️ CẢNH BÁO: Bạn có chắc chắn muốn xóa TOÀN BỘ ${count} từ vựng trong cơ sở dữ liệu (bao gồm cả các từ ngoài bộ đề/bộ lọc hiện tại)?\n\nThao tác này sẽ xóa sạch danh sách từ và toàn bộ tiến độ ôn tập (SRS), không thể hoàn tác!`);
  if (!confirmed) return;

  try {
    const res = await authFetch('/api/words', { method: 'DELETE' });
    if (res.ok) {
      thesaurusCache.clear();
      state.words = [];
      state.dueWords = [];
      state.currentCardIndex = 0;
      state.srsIndex = 0;
      state.examFilter = { deck: '', section: '', group: '', crossOnly: false };
      state.examDeckSearch = '';
      saveExamFilter(state.examFilter);
      renderExamFilterBar();
      await loadExamDeckTree();
      renderVocabTable();
      renderFlashcard();
      renderSrsCard();
      loadStats();
      showToast(`🗑️ Đã xóa sạch toàn bộ ${count} từ vựng trong cơ sở dữ liệu!`);
    } else if (res.status === 401 || res.status === 403) {
      showToast(`🔒 Bị từ chối (HTTP ${res.status}): Máy chủ đang bật bảo vệ ADMIN_API_KEY nên không thể xóa toàn bộ từ vựng từ trình duyệt.`);
    } else {
      showToast('Có lỗi xảy ra khi xóa danh sách từ');
    }
  } catch (err) {
    console.error('Error clearing words:', err);
    showToast('Lỗi kết nối máy chủ');
  }
}

// ==========================================
// File Upload & Modal Handlers
// ==========================================
let selectedUploadFile = null;
const ALLOWED_UPLOAD_EXTS = ['pdf', 'docx', 'txt', 'csv'];

function formatFileSize(bytes) {
  if (!bytes || bytes <= 0) return '0 B';
  if (bytes < 1024) return bytes + ' B';
  if (bytes < 1024 * 1024) return (bytes / 1024).toFixed(1) + ' KB';
  return (bytes / (1024 * 1024)).toFixed(1) + ' MB';
}

function setSelectedUploadFile(file) {
  if (!file) return;
  const rawName = String(file.name || '');
  const ext = rawName.includes('.') ? rawName.split('.').pop().toLowerCase() : '';
  if (!ALLOWED_UPLOAD_EXTS.includes(ext)) {
    selectedUploadFile = null;
    const fileInput = document.getElementById('file-input');
    if (fileInput) fileInput.value = '';
    showToast('Định dạng file không được hỗ trợ! Chỉ chấp nhận: PDF, DOCX, TXT, CSV.');
    return;
  }
  selectedUploadFile = file;
  const sizeStr = formatFileSize(file.size);
  const dropTextEl = document.getElementById('drop-text');
  const iconBox = document.getElementById('drop-icon-box');

  if (ext === 'pdf') {
    if (iconBox) {
      iconBox.className = 'w-12 h-12 mx-auto mb-3 rounded-2xl bg-rose-100 dark:bg-rose-950/70 text-rose-600 dark:text-rose-400 flex items-center justify-center transition-transform scale-110 shadow-sm';
      iconBox.innerHTML = '<i data-lucide="file-text" class="w-6 h-6"></i>';
    }
    if (dropTextEl) {
      dropTextEl.innerHTML = `<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-black bg-rose-100 text-rose-700 dark:bg-rose-950/80 dark:text-rose-300 mr-1.5 uppercase font-mono">PDF</span> Đã chọn: <strong class="text-slate-800 dark:text-zinc-100">${escapeHtml(file.name)}</strong> (${sizeStr})`;
    }
  } else {
    if (iconBox) {
      iconBox.className = 'w-12 h-12 mx-auto mb-3 rounded-2xl bg-indigo-100 dark:bg-indigo-900/50 text-indigo-600 dark:text-indigo-300 flex items-center justify-center transition-transform scale-110 shadow-sm';
      iconBox.innerHTML = '<i data-lucide="file-check" class="w-6 h-6"></i>';
    }
    if (dropTextEl) {
      dropTextEl.innerHTML = `<span class="inline-flex items-center px-2 py-0.5 rounded text-xs font-bold bg-indigo-100 text-indigo-700 dark:bg-indigo-950/80 dark:text-indigo-300 mr-1.5 uppercase font-mono">${escapeHtml(ext.toUpperCase())}</span> Đã chọn: <strong class="text-slate-800 dark:text-zinc-100">${escapeHtml(file.name)}</strong> (${sizeStr})`;
    }
  }
  refreshIcons(document.getElementById('drop-zone'));
}

function resetUploadDropZone() {
  selectedUploadFile = null;
  const fileInput = document.getElementById('file-input');
  if (fileInput) fileInput.value = '';
  const iconBox = document.getElementById('drop-icon-box');
  if (iconBox) {
    iconBox.className = 'w-12 h-12 mx-auto mb-3 rounded-2xl bg-indigo-100 dark:bg-indigo-900/50 text-indigo-600 dark:text-indigo-300 flex items-center justify-center transition-transform group-hover:scale-105 shadow-sm';
    iconBox.innerHTML = '<i data-lucide="file-up" class="w-6 h-6"></i>';
  }
  const dropTextEl = document.getElementById('drop-text');
  if (dropTextEl) {
    dropTextEl.innerHTML = `Kéo thả file vào đây hoặc <span class="text-indigo-600 dark:text-indigo-400 underline font-bold">chọn từ máy tính</span>`;
  }
  refreshIcons(document.getElementById('drop-zone'));
}

function initUploadDropZone() {
  const dropZone = document.getElementById('drop-zone');
  if (!dropZone || dropZone.dataset.dndBound) return;
  dropZone.dataset.dndBound = 'true';

  ['dragenter', 'dragover'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.add('border-indigo-500', 'bg-indigo-100/60', 'dark:bg-indigo-950/50', 'scale-[1.01]');
    });
  });

  ['dragleave', 'dragend'].forEach(eventName => {
    dropZone.addEventListener(eventName, (e) => {
      e.preventDefault();
      e.stopPropagation();
      dropZone.classList.remove('border-indigo-500', 'bg-indigo-100/60', 'dark:bg-indigo-950/50', 'scale-[1.01]');
    });
  });

  dropZone.addEventListener('drop', (e) => {
    e.preventDefault();
    e.stopPropagation();
    dropZone.classList.remove('border-indigo-500', 'bg-indigo-100/60', 'dark:bg-indigo-950/50', 'scale-[1.01]');
    const files = e.dataTransfer?.files;
    if (files && files.length > 0) {
      setSelectedUploadFile(files[0]);
    }
  });
}

function openUploadModal() {
  captureModalFocusTrigger();
  initUploadDropZone();
  updateAiStatusBadges();
  const modal = document.getElementById('modal-upload');
  modal.classList.remove('hidden');
  focusModalSafely(modal);
}

function closeUploadModal() {
  document.getElementById('modal-upload').classList.add('hidden');
  resetUploadDropZone();
  restoreModalFocusTrigger();
}

function showImportReportModal(uploadData) {
  const modal = document.getElementById('modal-import-report');
  const body = document.getElementById('import-report-body');
  if (!modal || !body || !uploadData || !uploadData.import_report) return;

  const r = uploadData.import_report;
  const total = Number(r.total) || 0;
  const trapReady = Number(r.trap_ready) || 0;
  const phraseCount = Number(r.phrase_count) || 0;
  const adapterName = escapeHtml(r.adapter || uploadData.adapter || 'structured');
  const deckEntries = Object.entries(r.decks || {});
  const warnings = Array.isArray(r.warnings) ? r.warnings : [];

  const decksHtml = deckEntries.length
    ? `<div class="flex flex-wrap gap-1.5 pt-1">${deckEntries.map(([slug, cnt]) =>
        `<span class="px-2.5 py-1 rounded-full text-xs font-semibold bg-indigo-50 dark:bg-indigo-950/50 text-indigo-700 dark:text-indigo-300 border border-indigo-200/70 dark:border-indigo-800/50">${escapeHtml(slug)} (${Number(cnt) || 0})</span>`
      ).join('')}</div>`
    : '';

  const warningsHtml = warnings.length
    ? `<details class="rounded-xl border border-amber-200 dark:border-amber-800/60 bg-amber-50/70 dark:bg-amber-950/30 p-3">
        <summary class="cursor-pointer text-xs font-bold text-amber-800 dark:text-amber-300">Cảnh báo nhập (${warnings.length})</summary>
        <ul class="mt-2 space-y-1 text-xs text-amber-900 dark:text-amber-200 list-disc pl-4">
          ${warnings.map(w => `<li>${escapeHtml(w)}</li>`).join('')}
        </ul>
      </details>`
    : '';

  const allDeckSlugs = deckEntries.map(([slug]) => slug).filter(Boolean);
  const enrichHtml = (trapReady < total && allDeckSlugs.length > 0)
    ? `<div class="pt-2 border-t border-slate-100 dark:border-zinc-800 flex items-center justify-between gap-2">
        <span class="text-xs text-slate-500 dark:text-zinc-400">Còn ${total - trapReady} từ thiếu đồng/trái nghĩa cho chế độ Bẫy.</span>
        <button id="btn-enrich-thesaurus-modal" type="button" data-decks="${escapeHtml(JSON.stringify(allDeckSlugs))}" onclick="if(typeof enrichDeckThesaurus==='function') enrichDeckThesaurus(this.getAttribute('data-decks'))" class="px-3 py-1.5 bg-amber-700 hover:bg-amber-800 text-white text-xs font-bold rounded-xl transition cursor-pointer whitespace-nowrap">Bổ sung đồng/trái nghĩa</button>
      </div>`
    : '';

  body.innerHTML = `
    <p class="font-semibold text-slate-800 dark:text-zinc-100">
      Đã nhập <span class="text-indigo-600 dark:text-indigo-400 font-black">${total}</span> từ
      (adapter: <span class="font-mono text-xs px-1.5 py-0.5 rounded bg-slate-100 dark:bg-zinc-800">${adapterName}</span>)
      · <span class="text-emerald-600 dark:text-emerald-400 font-bold">${trapReady}</span> từ đủ dữ liệu cho chế độ Bẫy
      · <span class="text-violet-600 dark:text-violet-400 font-bold">${phraseCount}</span> cụm từ
    </p>
    ${decksHtml}
    ${warningsHtml}
    ${enrichHtml}
  `;

  captureModalFocusTrigger();
  modal.classList.remove('hidden');
  modal.classList.add('flex');
  refreshIcons(modal);
  focusModalSafely(modal);
}

function closeImportReportModal() {
  const modal = document.getElementById('modal-import-report');
  if (!modal) return;
  modal.classList.add('hidden');
  modal.classList.remove('flex');
  restoreModalFocusTrigger();
}

async function enrichDeckThesaurus(decksInput) {
  if (!decksInput) return;
  let deckSlugs = [];
  if (Array.isArray(decksInput)) {
    deckSlugs = decksInput.filter(Boolean);
  } else {
    try {
      const parsed = JSON.parse(decksInput);
      deckSlugs = Array.isArray(parsed) ? parsed.filter(Boolean) : [String(decksInput)];
    } catch (e) {
      deckSlugs = [String(decksInput)];
    }
  }
  if (deckSlugs.length === 0) return;

  const btn = document.getElementById('btn-enrich-thesaurus-modal');
  if (btn) {
    btn.disabled = true;
    btn.textContent = 'Đang bổ sung...';
  }
  try {
    let totalEnriched = 0;
    let remainingBudget = 50;
    for (const slug of deckSlugs) {
      if (remainingBudget <= 0) break;
      const res = await authFetch('/api/words/enrich-thesaurus', {
        method: 'POST',
        headers: Object.assign({ 'Content-Type': 'application/json' }, buildAiHeaders()),
        body: JSON.stringify({ deck: slug, limit: Math.min(30, remainingBudget) }),
      });
      const data = await res.json();
      if (!res.ok) throw new Error(data.detail || `HTTP ${res.status}`);
      const cnt = Number(data.enriched_count) || 0;
      totalEnriched += cnt;
      remainingBudget -= Math.max(cnt, Number(data.checked) || 0);
    }
    showToast(`✅ Đã bổ sung đồng/trái nghĩa cho ${totalEnriched} từ.`);
    await loadExamDeckTree();
    await loadWords();
    if (btn) {
      btn.textContent = `Đã bổ sung (${totalEnriched})`;
    }
  } catch (err) {
    console.error('Enrich thesaurus failed:', err);
    showToast(`⚠️ Không thể bổ sung đồng/trái nghĩa: ${err.message}`);
    if (btn) {
      btn.disabled = false;
      btn.textContent = 'Bổ sung đồng/trái nghĩa';
    }
  }
}

function handleFileSelect(e) {
  const file = e.target.files[0];
  if (!file) return;
  setSelectedUploadFile(file);
}

async function startUpload() {
  if (!selectedUploadFile) {
    showToast('Vui lòng chọn một file PDF, Word (.docx), TXT hoặc CSV trước');
    return;
  }

  const btn = document.getElementById('btn-submit-upload');
  btn.disabled = true;
  const isPdf = selectedUploadFile.name.toLowerCase().endsWith('.pdf');
  const uploadLabel = btn.querySelector('.uiv-cta-label');
  const uploadIcon = btn.querySelector('.uiv-cta-icon');
  const prevIconHtml = uploadIcon ? uploadIcon.innerHTML : '';
  const loadingText = isPdf ? 'Đang bóc tách và trích xuất từ vựng từ PDF...' : 'Đang trích xuất từ vựng...';
  if (uploadLabel) {
    uploadLabel.textContent = loadingText;
    if (uploadIcon) uploadIcon.innerHTML = '<i data-lucide="loader-2" class="w-4 h-4 animate-spin"></i>';
  } else {
    btn.innerHTML = `<i data-lucide="loader-2" class="w-4 h-4 mr-2 animate-spin inline"></i><span>${loadingText}</span>`;
  }
  refreshIcons(btn);

  const formData = new FormData();
  formData.append('file', selectedUploadFile);
  formData.append('max_words', document.getElementById('upload-max-words').value);

  try {
    const res = await authFetch('/api/upload', {
      method: 'POST',
      headers: buildAiHeaders(),
      body: formData
    });
    const data = await res.json();
    if (!res.ok) throw new Error(data.detail || 'Lỗi xử lý file');

    closeUploadModal();
    if (data.import_report) {
      const r = data.import_report;
      const summary = `Đã nhập ${r.total || data.extracted_count || 0} từ (adapter: ${r.adapter || data.adapter || 'structured'}) · ${r.trap_ready || 0} từ đủ dữ liệu cho chế độ Bẫy · ${r.phrase_count || 0} cụm từ`;
      showToast(summary);
      showImportReportModal(data);
    } else {
      const usedMode = data.extraction_mode === 'ai'
        ? `AI (${data.ai_provider || state.aiProvider}/${data.ai_model || state.aiModel})`
        : 'Smart NLP Offline';
      if (data.ai_warning) {
        showToast(`⚠️ Trích xuất ${data.extracted_count} từ bằng ${usedMode} — ${data.ai_warning}`);
      } else {
        showToast(`🎉 Trích xuất ${usedMode} thành công ${data.extracted_count} từ vựng từ ${data.filename}!`);
      }
    }
    triggerConfetti();

    // Reload all data
    if (typeof loadExamDeckTree === 'function') await loadExamDeckTree();
    await loadWords();
    await loadStats();
    await loadDocuments();

    // Reset upload state
    resetUploadDropZone();
    
    // Switch to flashcards
    switchTab('flashcards');
  } catch (err) {
    alert(`Lỗi trích xuất: ${err.message}`);
  } finally {
    btn.disabled = false;
    if (uploadLabel) {
      uploadLabel.textContent = 'Bắt đầu trích xuất';
      if (uploadIcon && prevIconHtml) uploadIcon.innerHTML = prevIconHtml;
    } else {
      btn.innerHTML = 'Bắt đầu trích xuất';
    }
    refreshIcons(btn);
  }
}

// ==========================================
// Theme & Appearance Handlers
// ==========================================
function initTheme() {
  const savedMode = localStorage.getItem('vocabmaster_theme_mode') || 'system';
  const savedColor = localStorage.getItem('vocabmaster_theme_color') || 'indigo';

  applyThemeColor(savedColor);
  applyThemeMode(savedMode);
  initFont();
  initFontScale();

  if (window.matchMedia && !state.isThemeListenerAttached) {
    state.isThemeListenerAttached = true;
    window.matchMedia('(prefers-color-scheme: dark)').addEventListener('change', () => {
      if (state.themeMode === 'system') {
        applyThemeMode('system');
      }
    });
  }
}

function applyThemeMode(mode) {
  state.themeMode = mode;
  let isDark = false;
  if (mode === 'dark') {
    isDark = true;
  } else if (mode === 'light') {
    isDark = false;
  } else {
    isDark = window.matchMedia && window.matchMedia('(prefers-color-scheme: dark)').matches;
  }

  if (isDark) {
    document.documentElement.classList.add('dark');
  } else {
    document.documentElement.classList.remove('dark');
  }

  document.querySelectorAll('.theme-mode-btn').forEach(btn => {
    if (btn.dataset.mode === mode) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });

  window.VocabUI?.syncThemeToggle?.(isDark);
  applyBackgroundDOM();
}

function setThemeMode(mode) {
  localStorage.setItem('vocabmaster_theme_mode', mode);
  applyThemeMode(mode);
}

function applyThemeColor(color) {
  state.themeColor = color;
  document.documentElement.setAttribute('data-theme', color);

  document.querySelectorAll('.theme-color-btn').forEach(btn => {
    if (btn.dataset.color === color) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });
}

function setThemeColor(color) {
  localStorage.setItem('vocabmaster_theme_color', color);
  applyThemeColor(color);
}

// ==========================================
// Typography & Font Handlers
// ==========================================
const APP_FONTS = {
  'be-vietnam-pro': {
    name: 'Be Vietnam Pro',
    label: 'Be Vietnam Pro ⭐ (Chuẩn tiếng Việt)',
    family: "'Be Vietnam Pro', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    letterSpacing: '-0.012em'
  },
  'lexend': {
    name: 'Lexend',
    label: 'Lexend (Thoáng mắt, chống mỏi)',
    family: "'Lexend', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    letterSpacing: '-0.005em'
  },
  'plus-jakarta-sans': {
    name: 'Plus Jakarta Sans',
    label: 'Plus Jakarta Sans (Bo góc quốc tế)',
    family: "'Plus Jakarta Sans', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    letterSpacing: '-0.012em'
  },
  'inter': {
    name: 'Inter',
    label: 'Inter (Chuẩn công nghệ)',
    family: "'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    letterSpacing: '-0.011em'
  },
  'nunito': {
    name: 'Nunito',
    label: 'Nunito (Mềm mại thân thiện)',
    family: "'Nunito', -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif",
    letterSpacing: '0em'
  }
};

const OPTIONAL_GOOGLE_FONT_URLS = {
  'lexend': 'https://fonts.googleapis.com/css2?family=Lexend:wght@300;400;500;600;700&display=swap',
  'plus-jakarta-sans': 'https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap',
  'inter': 'https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap',
  'nunito': 'https://fonts.googleapis.com/css2?family=Nunito:wght@400;600;700;800&display=swap'
};

function ensureOptionalFontLoaded(fontKey) {
  const href = OPTIONAL_GOOGLE_FONT_URLS[fontKey];
  if (!href) return;
  const linkId = `vocab-font-${fontKey}`;
  if (document.getElementById(linkId)) return;
  const link = document.createElement('link');
  link.id = linkId;
  link.rel = 'stylesheet';
  link.href = href;
  document.head.appendChild(link);
}

function initFont() {
  const savedFont = localStorage.getItem('vocabmaster_font') || 'be-vietnam-pro';
  applyFont(savedFont);
}

function applyFont(fontKey) {
  ensureOptionalFontLoaded(fontKey);
  const fontObj = APP_FONTS[fontKey] || APP_FONTS['be-vietnam-pro'];
  state.currentFont = fontKey;

  document.documentElement.style.setProperty('--app-font', fontObj.family);
  document.documentElement.style.setProperty('--app-letter-spacing', fontObj.letterSpacing);

  const selectEl = document.getElementById('settings-font-family');
  if (selectEl) selectEl.value = fontKey;

  const previewLabel = document.getElementById('font-current-preview');
  if (previewLabel) previewLabel.textContent = fontObj.name;
}

function setFontFamily(fontKey) {
  localStorage.setItem('vocabmaster_font', fontKey);
  applyFont(fontKey);
  showToast(`Đã đổi phông chữ sang ${APP_FONTS[fontKey]?.name || fontKey}`);
}

function initFontScale() {
  const savedScale = localStorage.getItem('vocabmaster_font_scale') || 'normal';
  applyFontScale(savedScale);
}

function applyFontScale(scale) {
  state.fontScale = scale;
  if (scale === 'normal') {
    document.documentElement.removeAttribute('data-font-scale');
  } else {
    document.documentElement.setAttribute('data-font-scale', scale);
  }

  document.querySelectorAll('.font-scale-btn').forEach(btn => {
    if (btn.dataset.scale === scale) {
      btn.classList.add('active');
    } else {
      btn.classList.remove('active');
    }
  });
}

function setFontScale(scale) {
  localStorage.setItem('vocabmaster_font_scale', scale);
  applyFontScale(scale);
  const scaleNames = { 'normal': 'Vừa (100%)', 'medium': 'Lớn (+10%)', 'large': 'Rất lớn (+20%)' };
  showToast(`Đã đổi cỡ chữ sang ${scaleNames[scale] || scale}`);
}

function isLowEndDeviceHeuristic() {
  try {
    const cores = navigator.hardwareConcurrency || 8;
    const mem = navigator.deviceMemory || 8;
    const reduced = typeof window.matchMedia === 'function' && window.matchMedia('(prefers-reduced-motion: reduce)').matches;
    return cores <= 4 || mem <= 4 || reduced;
  } catch (_) {
    return false;
  }
}

function applyPerfMode(mode) {
  const resolved = ['auto', 'smooth', 'full'].includes(mode) ? mode : 'auto';
  const enableLite = resolved === 'smooth' || (resolved === 'auto' && isLowEndDeviceHeuristic());
  document.documentElement.classList.toggle('uiv-lite-gpu', enableLite);
  document.querySelectorAll('.perf-mode-btn').forEach(btn => {
    const isActive = btn.dataset.perfMode === resolved;
    btn.classList.toggle('active', isActive);
    btn.classList.toggle('border-indigo-500', isActive);
    btn.classList.toggle('bg-indigo-50', isActive);
    btn.classList.toggle('text-indigo-700', isActive);
    btn.classList.toggle('dark:bg-indigo-950/40', isActive);
    btn.classList.toggle('dark:text-indigo-300', isActive);
  });
}

function initPerfMode() {
  const saved = localStorage.getItem('vocab_perf_mode') || 'auto';
  applyPerfMode(saved);
}

function setPerfMode(mode) {
  localStorage.setItem('vocab_perf_mode', mode);
  applyPerfMode(mode);
  const labels = {
    'auto': 'Tự động (Theo cấu hình máy)',
    'smooth': 'Bật mượt cho máy yếu',
    'full': 'Đầy đủ hiệu ứng'
  };
  showToast(`Chế độ hiển thị: ${labels[mode] || mode}`);
}

// ==========================================
// Custom Background Handlers
// ==========================================
function initBackground() {
  const savedUrl = userStorageGet('vocabmaster_bg_url') || '';
  const savedOverlay = parseInt(userStorageGet('vocabmaster_bg_overlay') || '35', 10);
  const savedBlur = parseInt(userStorageGet('vocabmaster_bg_blur') || '0', 10);
  const savedPreset = userStorageGet('vocabmaster_bg_preset') || 'none';

  state.bgUrl = savedUrl;
  state.bgOverlay = savedOverlay;
  state.bgBlur = savedBlur;
  state.bgPreset = savedPreset;

  applyBackgroundDOM();
}

function isValidBgUrl(url) {
  if (typeof url !== 'string') return false;
  const trimmed = url.trim();
  if (!trimmed) return false;
  if (!(trimmed.startsWith('/api/uploads/') || trimmed.startsWith('/static/') || trimmed.startsWith('/uploads/') || trimmed.startsWith('https://'))) {
    return false;
  }
  if (/["'()\\\s\x00-\x1F\x7F]/.test(trimmed)) {
    return false;
  }
  return true;
}

function applyBackgroundDOM() {
  const bgLayer = document.getElementById('app-bg-layer');
  const bgOverlay = document.getElementById('app-bg-overlay');
  const removeBtn = document.getElementById('btn-remove-bg');
  const controlsPanel = document.getElementById('bg-controls-panel');
  const overlaySlider = document.getElementById('bg-overlay-slider');
  const blurSlider = document.getElementById('bg-blur-slider');
  const overlayVal = document.getElementById('bg-overlay-val');
  const blurVal = document.getElementById('bg-blur-val');

  const safeBgUrl = isValidBgUrl(state.bgUrl) ? state.bgUrl.trim() : '';

  if (safeBgUrl) {
    document.body.classList.add('has-custom-bg');
    document.documentElement.classList.add('has-custom-bg');
    if (bgLayer) {
      bgLayer.style.filter = `blur(${state.bgBlur}px)`;
      bgLayer.style.opacity = '1';
      if (safeBgUrl.startsWith('/api/uploads/')) {
        if (state.bgLoadedUrl === safeBgUrl && state.bgBlobUrl) {
          bgLayer.style.backgroundImage = `url("${state.bgBlobUrl}")`;
        } else if (state._sessionBootstrapped) {
          if (state._bgFetchCtrl) {
            try { state._bgFetchCtrl.abort(); } catch (_) {}
          }
          const ctrl = new AbortController();
          state._bgFetchCtrl = ctrl;
          const loadSeq = ++state._bgLoadSeq;
          authFetch(safeBgUrl, { signal: ctrl.signal })
            .then((res) => (res.ok ? res.blob() : null))
            .then((blob) => {
              if (state._bgLoadSeq !== loadSeq) return;
              state._bgFetchCtrl = null;
              if (!blob) {
                document.body.classList.remove('has-custom-bg');
                document.documentElement.classList.remove('has-custom-bg');
                bgLayer.style.backgroundImage = 'none';
                bgLayer.style.opacity = '0';
                if (bgOverlay) bgOverlay.style.opacity = '0';
                return;
              }
              revokeBackgroundBlobUrl();
              const blobUrl = URL.createObjectURL(blob);
              state.bgBlobUrl = blobUrl;
              state.bgLoadedUrl = safeBgUrl;
              bgLayer.style.backgroundImage = `url("${blobUrl}")`;
            })
            .catch(() => {});
        }
      } else {
        state._bgLoadSeq += 1;
        revokeBackgroundBlobUrl();
        state.bgLoadedUrl = safeBgUrl;
        bgLayer.style.backgroundImage = `url("${safeBgUrl}")`;
      }
    }
    if (bgOverlay) {
      const isDark = document.documentElement.classList.contains('dark');
      const alpha = (state.bgOverlay / 100).toFixed(2);
      bgOverlay.style.backgroundColor = isDark ? `rgba(0, 0, 0, ${alpha})` : `rgba(255, 255, 255, ${alpha})`;
      bgOverlay.style.opacity = '1';
    }
    if (removeBtn) removeBtn.classList.remove('hidden');
    if (controlsPanel) controlsPanel.classList.remove('hidden');
  } else {
    state._bgLoadSeq += 1;
    revokeBackgroundBlobUrl();
    document.body.classList.remove('has-custom-bg');
    document.documentElement.classList.remove('has-custom-bg');
    if (bgLayer) {
      bgLayer.style.backgroundImage = 'none';
      bgLayer.style.opacity = '0';
    }
    if (bgOverlay) {
      bgOverlay.style.opacity = '0';
    }
    if (removeBtn) removeBtn.classList.add('hidden');
    if (controlsPanel) controlsPanel.classList.add('hidden');
  }

  if (overlaySlider) overlaySlider.value = state.bgOverlay;
  if (overlayVal) overlayVal.textContent = `${state.bgOverlay}%`;
  if (blurSlider) blurSlider.value = state.bgBlur;
  if (blurVal) blurVal.textContent = `${state.bgBlur}px`;

  document.querySelectorAll('.bg-preset-thumb').forEach(el => {
    if (el.dataset.preset === (safeBgUrl ? state.bgPreset : 'none')) {
      el.classList.add('active');
    } else {
      el.classList.remove('active');
    }
  });
}

function setBackgroundPreset(presetKey) {
  if (BG_PRESETS[presetKey]) {
    state.bgUrl = BG_PRESETS[presetKey];
    state.bgPreset = presetKey;
    userStorageSet('vocabmaster_bg_url', state.bgUrl);
    userStorageSet('vocabmaster_bg_preset', presetKey);
    applyBackgroundDOM();
    showToast('Đã áp dụng hình nền mẫu!');
  }
}

async function handleBackgroundUpload(e) {
  const file = e.target.files && e.target.files[0];
  if (!file) return;

  const statusText = document.getElementById('bg-upload-status');
  if (statusText) statusText.textContent = 'Đang tải ảnh lên...';

  const formData = new FormData();
  formData.append('file', file);

  try {
    const res = await authFetch('/api/upload-background', {
      method: 'POST',
      body: formData
    });
    const data = await res.json();
    if (!res.ok || !data.success) {
      throw new Error(data.detail || data.message || 'Lỗi khi tải ảnh');
    }

    state.bgUrl = data.url;
    state.bgPreset = 'custom';
    userStorageSet('vocabmaster_bg_url', state.bgUrl);
    userStorageSet('vocabmaster_bg_preset', 'custom');
    applyBackgroundDOM();
    showToast('Tải ảnh nền lên thành công!');
  } catch (err) {
    alert(`Không thể tải ảnh nền: ${err.message}`);
  } finally {
    if (statusText) statusText.textContent = 'Tải ảnh từ máy lên làm hình nền...';
    e.target.value = '';
  }
}

function removeBackground() {
  state.bgUrl = '';
  state.bgPreset = 'none';
  userStorageRemove('vocabmaster_bg_url');
  userStorageSet('vocabmaster_bg_preset', 'none');
  applyBackgroundDOM();
  authFetch('/api/delete-background', { method: 'DELETE' }).catch(() => {});
  showToast('Đã khôi phục nền trơn mặc định.');
}

function updateBackgroundOverlay(val) {
  state.bgOverlay = parseInt(val, 10);
  userStorageSet('vocabmaster_bg_overlay', state.bgOverlay);
  applyBackgroundDOM();
}

function updateBackgroundBlur(val) {
  state.bgBlur = parseInt(val, 10);
  userStorageSet('vocabmaster_bg_blur', state.bgBlur);
  applyBackgroundDOM();
}

// ==========================================
// Settings Modal & Multi-Provider AI Handlers
// ==========================================
function setBadgeLabel(badgeEl, text) {
  if (!badgeEl) return;
  const span = badgeEl.querySelector('span');
  if (span) {
    span.textContent = text;
  } else {
    badgeEl.textContent = text;
  }
}

function getMergedProviderModels(provider) {
  const normProvider = normalizeAiProvider(provider);
  const cfg = AI_PROVIDERS_CONFIG[normProvider];
  const liveList = (state.aiLiveModels && Array.isArray(state.aiLiveModels[normProvider]))
    ? state.aiLiveModels[normProvider]
    : [];
  const merged = [];
  const seen = new Set();
  liveList.concat(cfg.models || []).forEach((m) => {
    const clean = String(m || '').trim();
    if (clean && !seen.has(clean)) {
      seen.add(clean);
      merged.push(clean);
    }
  });
  return merged;
}

function populateAiModelSelect(provider, preferredModel) {
  const normProvider = normalizeAiProvider(provider);
  const cfg = AI_PROVIDERS_CONFIG[normProvider];
  const modelSelect = document.getElementById('settings-ai-model');
  const customWrap = document.getElementById('settings-ai-custom-model-wrap');
  const customInput = document.getElementById('settings-ai-custom-model');
  if (!modelSelect) return;

  const targetModel = normalizeClientModel(normProvider, preferredModel || cfg.defaultModel);
  const availableModels = getMergedProviderModels(normProvider);
  modelSelect.innerHTML = '';

  availableModels.forEach((m) => {
    const opt = document.createElement('option');
    opt.value = m;
    opt.textContent = m;
    modelSelect.appendChild(opt);
  });

  const customOpt = document.createElement('option');
  customOpt.value = '__custom__';
  customOpt.textContent = availableModels.length > 0 ? 'Khác (Nhập tên model...)' : 'Nhập tên model...';
  modelSelect.appendChild(customOpt);

  if (availableModels.includes(targetModel)) {
    modelSelect.value = targetModel;
    if (customWrap) customWrap.classList.add('hidden');
    if (customInput) customInput.value = '';
  } else {
    modelSelect.value = '__custom__';
    if (customWrap) customWrap.classList.remove('hidden');
    if (customInput) {
      customInput.placeholder = cfg.defaultModel;
      customInput.value = targetModel || cfg.defaultModel;
    }
  }
}

async function refreshAiModels(silent = false) {
  const { provider, cfg, model, baseUrl, rawKey, key } = getPendingAiFormValues();
  const statusEl = document.getElementById('settings-key-status');
  const refreshBtn = document.getElementById('btn-refresh-ai-models');

  if (rawKey && !isValidHeaderAscii(key)) {
    if (!silent && statusEl) {
      statusEl.textContent = '✗ API Key chứa ký tự không hợp lệ (chỉ hỗ trợ ASCII).';
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    }
    return;
  }

  if (provider === 'custom') {
    if (!/^https?:\/\/.+/i.test(baseUrl) || !isValidHeaderAscii(baseUrl)) {
      if (!silent && statusEl) {
        statusEl.textContent = '✗ Vui lòng nhập Base URL hợp lệ trước khi tải danh sách model.';
        statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
      }
      return;
    }
  } else if (!key) {
    if (!silent && statusEl) {
      statusEl.textContent = 'Vui lòng nhập API Key để tải danh sách model mới nhất.';
      statusEl.className = 'text-xs mt-1.5 text-rose-500';
    }
    return;
  }

  if (refreshBtn) {
    refreshBtn.disabled = true;
    const icon = refreshBtn.querySelector('svg, i');
    if (icon) icon.classList.add('animate-spin');
  }
  if (!silent && statusEl) {
    statusEl.textContent = `Đang tải danh sách model mới nhất từ ${cfg.label}...`;
    statusEl.className = 'text-xs mt-1.5 text-indigo-500';
  }

  try {
    const headers = {
      'Content-Type': 'application/json',
      ...buildAiHeaders({ provider, model, baseUrl, key })
    };
    const res = await authFetch('/api/ai/models', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        provider,
        base_url: provider === 'custom' ? baseUrl : ''
      })
    });
    const data = await res.json().catch(() => ({}));

    if (res.ok && data && data.success && Array.isArray(data.models) && data.models.length > 0) {
      if (!state.aiLiveModels || typeof state.aiLiveModels !== 'object') {
        state.aiLiveModels = {};
      }
      state.aiLiveModels[provider] = data.models;
      userStorageSet('vocab_ai_live_models', JSON.stringify(state.aiLiveModels));

      const nextSelected = data.models.includes(model) ? model : data.models[0];
      populateAiModelSelect(provider, nextSelected);

      if (!silent && statusEl) {
        statusEl.textContent = `✓ ${data.message || `Đã tải ${data.models.length} model từ ${cfg.label}.`}`;
        statusEl.className = 'text-xs mt-1.5 text-emerald-600 dark:text-emerald-400 font-medium';
      }
    } else if (!silent && statusEl) {
      const errMsg = (data && (data.message || data.detail)) || `Không thể tải danh sách model (HTTP ${res.status}).`;
      statusEl.textContent = `✗ ${errMsg}`;
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    }
  } catch (err) {
    if (!silent && statusEl) {
      statusEl.textContent = `✗ Lỗi tải danh sách model: ${err.message || 'Không thể kết nối máy chủ'}`;
      statusEl.className = 'text-xs mt-1.5 text-rose-500';
    }
  } finally {
    if (refreshBtn) {
      refreshBtn.disabled = false;
      const icon = refreshBtn.querySelector('svg, i');
      if (icon) icon.classList.remove('animate-spin');
    }
  }
}

function setKeyVisibilityState(visible) {
  const keyInput = document.getElementById('settings-gemini-key');
  const toggleBtn = document.getElementById('btn-toggle-key-visibility');
  if (keyInput) {
    keyInput.type = visible ? 'text' : 'password';
  }
  if (toggleBtn) {
    toggleBtn.innerHTML = `<i data-lucide="${visible ? 'eye-off' : 'eye'}" class="w-3.5 h-3.5"></i>`;
    refreshIcons(toggleBtn);
  }
}

function toggleApiKeyVisibility() {
  const keyInput = document.getElementById('settings-gemini-key');
  if (!keyInput) return;
  setKeyVisibilityState(keyInput.type === 'password');
}

function clearAiApiKey() {
  const keyInput = document.getElementById('settings-gemini-key');
  const statusEl = document.getElementById('settings-key-status');
  if (keyInput) {
    keyInput.value = '';
    keyInput.focus();
  }
  if (statusEl) {
    statusEl.textContent = 'Đã xóa ô API Key. Bấm "Lưu cài đặt" để chuyển về Offline hoặc nhập key mới.';
    statusEl.className = 'text-xs mt-1.5 text-slate-400 dark:text-zinc-500';
  }
}

function onAiModelChange() {
  const providerEl = document.getElementById('settings-ai-provider');
  const modelSelect = document.getElementById('settings-ai-model');
  const customWrap = document.getElementById('settings-ai-custom-model-wrap');
  const customInput = document.getElementById('settings-ai-custom-model');
  if (!modelSelect) return;

  const provider = normalizeAiProvider(providerEl ? providerEl.value : state.aiProvider);
  const cfg = AI_PROVIDERS_CONFIG[provider];
  const isCustomModel = modelSelect.value === '__custom__';
  if (customWrap) {
    customWrap.classList.toggle('hidden', !isCustomModel);
  }
  if (isCustomModel && customInput && !customInput.value.trim()) {
    customInput.placeholder = cfg.defaultModel;
    customInput.value = cfg.defaultModel;
  }
}

function onAiProviderChange() {
  const providerEl = document.getElementById('settings-ai-provider');
  const keyInput = document.getElementById('settings-gemini-key');
  const baseUrlWrap = document.getElementById('settings-ai-base-url-wrap');
  const baseUrlInput = document.getElementById('settings-ai-base-url');
  const docsLink = document.getElementById('settings-ai-key-link');
  const statusEl = document.getElementById('settings-key-status');
  if (!providerEl) return;

  const provider = normalizeAiProvider(providerEl.value);
  const cfg = AI_PROVIDERS_CONFIG[provider];

  const preferredModel = provider === state.aiProvider ? state.aiModel : cfg.defaultModel;
  populateAiModelSelect(provider, preferredModel);

  if (baseUrlWrap) {
    baseUrlWrap.classList.toggle('hidden', provider !== 'custom');
  }
  if (baseUrlInput) {
    baseUrlInput.value = state.aiBaseUrl || '';
  }

  const savedKey = getActiveAiKey(provider);
  if (keyInput) {
    keyInput.placeholder = cfg.placeholder;
    keyInput.value = savedKey;
  }
  setKeyVisibilityState(false);

  if (docsLink) {
    if (cfg.docsUrl) {
      docsLink.href = cfg.docsUrl;
      docsLink.classList.remove('hidden');
    } else {
      docsLink.classList.add('hidden');
    }
  }

  if (statusEl) {
    if (provider === 'custom') {
      statusEl.textContent = state.aiBaseUrl
        ? `Sẵn sàng dùng endpoint tùy chỉnh (${state.aiBaseUrl}).`
        : 'Nhập Base URL (ví dụ http://localhost:11434/v1) để dùng LLM local hoặc tương thích OpenAI.';
    } else if (savedKey) {
      statusEl.textContent = `Đã lưu API Key cho ${cfg.label}. Bấm "Kiểm tra" hoặc "Lưu cài đặt" để kích hoạt.`;
    } else {
      statusEl.textContent = 'Nếu để trống, ứng dụng sẽ dùng bộ phân tích từ vựng Smart NLP có sẵn (offline).';
    }
    statusEl.className = 'text-xs mt-1.5 text-slate-400 dark:text-zinc-500';
  }
}

function getPendingAiFormValues() {
  const providerEl = document.getElementById('settings-ai-provider');
  const modelSelect = document.getElementById('settings-ai-model');
  const customModelInput = document.getElementById('settings-ai-custom-model');
  const baseUrlInput = document.getElementById('settings-ai-base-url');
  const keyInput = document.getElementById('settings-gemini-key');

  const provider = normalizeAiProvider(providerEl ? providerEl.value : state.aiProvider);
  const cfg = AI_PROVIDERS_CONFIG[provider];

  let rawModel = modelSelect ? modelSelect.value : cfg.defaultModel;
  if (rawModel === '__custom__') {
    rawModel = customModelInput ? customModelInput.value.trim() : '';
  }
  const model = normalizeClientModel(provider, rawModel || cfg.defaultModel);
  const baseUrl = baseUrlInput ? baseUrlInput.value.trim().replace(/\/+$/, '') : '';
  const rawKey = keyInput ? keyInput.value : '';
  const key = sanitizeClientApiKey(rawKey);

  return { provider, cfg, model, baseUrl, rawKey, key };
}

function updateAiStatusBadges() {
  const active = isAiConfigured();
  const cfg = AI_PROVIDERS_CONFIG[state.aiProvider] || AI_PROVIDERS_CONFIG.gemini;
  const model = state.aiModel || cfg.defaultModel;

  const pill = document.getElementById('settings-ai-status-pill');
  if (pill) {
    if (active) {
      pill.textContent = 'AI đang bật';
      pill.className = 'px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-emerald-100 dark:bg-emerald-950/60 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800/50';
    } else {
      pill.textContent = 'Offline NLP';
      pill.className = 'px-2.5 py-0.5 rounded-full text-[11px] font-bold bg-slate-200/80 dark:bg-zinc-700 text-slate-600 dark:text-zinc-300';
    }
  }

  const uploadText = document.getElementById('upload-ai-mode-text');
  if (uploadText) {
    uploadText.textContent = active
      ? `Đang bật ${cfg.label} (${model}). File sẽ được phân tích ngữ cảnh chuyên sâu bằng AI.`
      : 'Đang dùng Smart NLP Offline (miễn phí, hoạt động 100% không cần API key).';
  } else {
    const uploadHint = document.getElementById('upload-ai-mode-hint');
    if (uploadHint) {
      uploadHint.textContent = active
        ? `💡 Chế độ trích xuất: Đang bật ${cfg.label} (${model}).`
        : '💡 Chế độ trích xuất: Đang dùng Smart NLP Offline.';
    }
  }

  const translatorBadge = document.getElementById('translator-engine-badge');
  if (translatorBadge) {
    setBadgeLabel(
      translatorBadge,
      active ? `${cfg.label} (${model}) + 108K Dict` : 'Smart Context + 108K Dict'
    );
  }

  const thesaurusBadge = document.getElementById('thesaurus-engine-badge');
  if (thesaurusBadge) {
    setBadgeLabel(
      thesaurusBadge,
      active ? `${cfg.label} (${model}) + Datamuse` : 'Datamuse + Google GTX'
    );
  }
}

function syncAiSettingsUI() {
  const providerEl = document.getElementById('settings-ai-provider');
  const keyInput = document.getElementById('settings-gemini-key');
  const baseUrlWrap = document.getElementById('settings-ai-base-url-wrap');
  const baseUrlInput = document.getElementById('settings-ai-base-url');
  const docsLink = document.getElementById('settings-ai-key-link');
  const statusEl = document.getElementById('settings-key-status');

  const provider = normalizeAiProvider(state.aiProvider);
  const cfg = AI_PROVIDERS_CONFIG[provider];

  if (providerEl) providerEl.value = provider;
  populateAiModelSelect(provider, state.aiModel);

  if (baseUrlWrap) baseUrlWrap.classList.toggle('hidden', provider !== 'custom');
  if (baseUrlInput) baseUrlInput.value = state.aiBaseUrl || '';

  const activeKey = getActiveAiKey(provider);
  if (keyInput) {
    keyInput.placeholder = cfg.placeholder;
    keyInput.value = activeKey;
  }
  setKeyVisibilityState(false);

  if (docsLink) {
    if (cfg.docsUrl) {
      docsLink.href = cfg.docsUrl;
      docsLink.classList.remove('hidden');
    } else {
      docsLink.classList.add('hidden');
    }
  }

  if (statusEl) {
    if (isAiConfigured()) {
      statusEl.textContent = `Đang bật AI: ${cfg.label} (${state.aiModel || cfg.defaultModel}).`;
      statusEl.className = 'text-xs mt-1.5 text-emerald-600 dark:text-emerald-400 font-medium';
    } else {
      statusEl.textContent = 'Nếu để trống, ứng dụng sẽ dùng bộ phân tích từ vựng Smart NLP có sẵn (offline).';
      statusEl.className = 'text-xs mt-1.5 text-slate-400 dark:text-zinc-500';
    }
  }

  updateAiStatusBadges();
}

function openSettingsModal() {
  captureModalFocusTrigger();
  syncAiSettingsUI();
  const voiceInput = document.getElementById('settings-tts-voice');
  if (voiceInput) voiceInput.value = state.ttsVoice;
  applyThemeMode(state.themeMode || localStorage.getItem('vocabmaster_theme_mode') || 'system');
  applyThemeColor(state.themeColor || localStorage.getItem('vocabmaster_theme_color') || 'indigo');
  applyPerfMode(localStorage.getItem('vocab_perf_mode') || 'auto');
  applyBackgroundDOM();
  const modal = document.getElementById('modal-settings');
  if (modal) {
    modal.querySelectorAll('img[data-src]').forEach((img) => {
      if (img.dataset.src && img.getAttribute('src') !== img.dataset.src) {
        img.src = img.dataset.src;
      }
    });
    modal.classList.remove('hidden');
    refreshIcons(modal);
    focusModalSafely(modal);
  }
}

function closeSettingsModal() {
  document.getElementById('modal-settings').classList.add('hidden');
  restoreModalFocusTrigger();
}

async function testGeminiKey() {
  const { provider, cfg, model, baseUrl, rawKey, key } = getPendingAiFormValues();
  const keyInput = document.getElementById('settings-gemini-key');
  const statusEl = document.getElementById('settings-key-status');
  const testBtn = document.getElementById('btn-test-ai-key');

  if (keyInput) keyInput.value = key;

  if (rawKey && !isValidHeaderAscii(key)) {
    statusEl.textContent = '✗ API Key chứa ký tự không hợp lệ (chỉ hỗ trợ ký tự ASCII).';
    statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    return;
  }

  if (provider === 'custom') {
    if (!/^https?:\/\/.+/i.test(baseUrl) || !isValidHeaderAscii(baseUrl)) {
      statusEl.textContent = '✗ Vui lòng nhập Base URL hợp lệ (bắt đầu bằng http:// hoặc https://).';
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
      return;
    }
  } else if (!key) {
    statusEl.textContent = 'Vui lòng nhập API Key để kiểm tra.';
    statusEl.className = 'text-xs mt-1.5 text-rose-500';
    return;
  }

  statusEl.textContent = `Đang kiểm tra kết nối ${cfg.label} (${model})...`;
  statusEl.className = 'text-xs mt-1.5 text-indigo-500';

  const prevBtnHtml = testBtn ? testBtn.innerHTML : 'Kiểm tra';
  if (testBtn) {
    testBtn.disabled = true;
    testBtn.classList.add('opacity-60', 'cursor-not-allowed');
    testBtn.textContent = 'Đang thử...';
  }

  try {
    const headers = {
      'Content-Type': 'application/json',
      ...buildAiHeaders({ provider, model, baseUrl, key })
    };
    const res = await authFetch('/api/test-ai-key', {
      method: 'POST',
      headers,
      body: JSON.stringify({
        provider,
        model,
        base_url: provider === 'custom' ? baseUrl : ''
      })
    });
    const data = await res.json().catch(() => ({}));

    if (res.ok && data && data.valid) {
      const verifiedModel = data.model || model;
      const latencyText = typeof data.latency_ms === 'number' ? ` · ${data.latency_ms}ms` : '';
      statusEl.textContent = `✓ ${data.message || 'Kết nối thành công'} (${verifiedModel}${latencyText}) (Đã tự động lưu)`;
      statusEl.className = 'text-xs mt-1.5 text-emerald-600 dark:text-emerald-400 font-bold';

      state.aiProvider = provider;
      state.aiModel = verifiedModel;
      if (provider === 'custom') {
        state.aiBaseUrl = baseUrl;
      }
      if (key) {
        state.aiKeys[provider] = key;
      } else if (provider === 'custom') {
        delete state.aiKeys[provider];
      }

      userStorageSet('vocab_ai_provider', state.aiProvider);
      userStorageSet('vocab_ai_model', state.aiModel);
      userStorageSet('vocab_ai_base_url', state.aiBaseUrl);
      userStorageSet('vocab_ai_keys', JSON.stringify(state.aiKeys));
      syncLegacyGeminiStorage();
      thesaurusCache.clear();
      translateCache.clear();
      updateAiStatusBadges();
      refreshAiModels(true).catch(() => {});
    } else {
      const errMsg = (data && (data.message || data.detail)) || `Lỗi HTTP ${res.status}`;
      statusEl.textContent = `✗ ${errMsg}`;
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    }
  } catch (err) {
    statusEl.textContent = `✗ Lỗi kiểm tra: ${err.message || 'Không thể kết nối máy chủ'}`;
    statusEl.className = 'text-xs mt-1.5 text-rose-500';
  } finally {
    if (testBtn) {
      testBtn.disabled = false;
      testBtn.classList.remove('opacity-60', 'cursor-not-allowed');
      testBtn.innerHTML = prevBtnHtml;
    }
  }
}

const testAiKey = testGeminiKey;

function saveSettings() {
  const { provider, cfg, model, baseUrl, rawKey, key } = getPendingAiFormValues();
  const keyInput = document.getElementById('settings-gemini-key');
  const statusEl = document.getElementById('settings-key-status');

  if (keyInput) keyInput.value = key;

  if (rawKey && !isValidHeaderAscii(key)) {
    if (statusEl) {
      statusEl.textContent = '✗ API Key chứa ký tự không hợp lệ (chỉ hỗ trợ ASCII).';
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    }
    showToast('API Key chứa ký tự không hợp lệ.');
    return;
  }

  if (provider === 'custom' && baseUrl && (!/^https?:\/\/.+/i.test(baseUrl) || !isValidHeaderAscii(baseUrl))) {
    if (statusEl) {
      statusEl.textContent = '✗ Base URL không hợp lệ (phải bắt đầu bằng http:// hoặc https://).';
      statusEl.className = 'text-xs mt-1.5 text-rose-500 font-medium';
    }
    showToast('Base URL không hợp lệ.');
    return;
  }

  const voice = document.getElementById('settings-tts-voice').value;
  state.aiProvider = provider;
  state.aiModel = model || cfg.defaultModel;
  if (provider === 'custom') {
    state.aiBaseUrl = baseUrl;
  }
  if (key) {
    state.aiKeys[provider] = key;
  } else {
    delete state.aiKeys[provider];
  }
  state.ttsVoice = voice;

  userStorageSet('vocab_ai_provider', state.aiProvider);
  userStorageSet('vocab_ai_model', state.aiModel);
  userStorageSet('vocab_ai_base_url', state.aiBaseUrl);
  userStorageSet('vocab_ai_keys', JSON.stringify(state.aiKeys));
  userStorageSet('vocab_tts_voice', voice);
  syncLegacyGeminiStorage();

  thesaurusCache.clear();
  translateCache.clear();
  updateAiStatusBadges();

  closeSettingsModal();
  showToast('Đã lưu cài đặt thành công!');
}

// ==========================================
// Add Manual Word Modal Handlers
// ==========================================
function openAddWordModal() {
  captureModalFocusTrigger();
  const modal = document.getElementById('modal-add-word');
  modal.classList.remove('hidden');
  focusModalSafely(modal);
}

function closeAddWordModal() {
  document.getElementById('modal-add-word').classList.add('hidden');
  restoreModalFocusTrigger();
}

async function submitManualWord() {
  const word = document.getElementById('manual-word').value.trim();
  const meaning = document.getElementById('manual-meaning').value.trim();
  const ipa = document.getElementById('manual-ipa').value.trim();
  const pos = document.getElementById('manual-pos').value;
  const example = document.getElementById('manual-example').value.trim();

  if (!word || !meaning) {
    showToast('Vui lòng nhập đầy đủ từ tiếng Anh và nghĩa tiếng Việt.');
    return;
  }

  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ word, meaning_vi: meaning, ipa, pos, example_sentence: example })
    });
    if (res.ok) {
      closeAddWordModal();
      document.getElementById('manual-word').value = '';
      document.getElementById('manual-meaning').value = '';
      document.getElementById('manual-ipa').value = '';
      document.getElementById('manual-example').value = '';
      showToast(`Đã thêm từ "${word}"`);
      thesaurusCache.clear();
      await loadWords();
      await loadStats();
    }
  } catch (err) {
    showToast('Lỗi khi thêm từ');
  }
}

// ==========================================
// Utility Functions (Toast & Confetti)
// ==========================================
let toastHideTimer = null;

function showToast(message) {
  const toast = document.getElementById('toast');
  const msg = document.getElementById('toast-message');
  if (!toast || !msg) return;

  msg.textContent = message;
  toast.removeAttribute('inert');
  toast.classList.remove('translate-y-20', 'opacity-0');
  toast.classList.add('translate-y-0', 'opacity-100');

  if (toastHideTimer) {
    clearTimeout(toastHideTimer);
    toastHideTimer = null;
  }

  if (typeof window.VocabUI?.showToastEffect === 'function') {
    window.VocabUI?.showToastEffect?.();
  } else {
    toastHideTimer = setTimeout(() => {
      toast.classList.remove('translate-y-0', 'opacity-100');
      toast.classList.add('translate-y-20', 'opacity-0');
      toast.setAttribute('inert', '');
      toastHideTimer = null;
    }, 2600);
  }
}

function triggerConfetti() {
  if (typeof confetti === 'function') {
    confetti({
      particleCount: 45,
      spread: 60,
      origin: { y: 0.6 },
      disableForReducedMotion: true
    });
  }
}


// ==========================================
// FEATURE 1: ADVANCED SRS MODES (CLOZE, SPELLING)
// ==========================================

function getSrsMode() {
  const select = document.getElementById('srs-mode-select');
  return select ? select.value : 'flashcard';
}

let srsTypingTimeout = null;

function checkSrsTyping() {
  const w = (state.dueWords || [])[state.srsIndex];
  if (!w) return;
  const input = document.getElementById('srs-typing-input');
  if (!input) return;
  const userText = input.value.trim().toLowerCase();
  const correctText = w.word.trim().toLowerCase();
  
  const wordEl = document.getElementById('srs-word');
  const ipaEl = document.getElementById('srs-ipa');
  const exampleEl = document.getElementById('srs-example');
  const srsWordText = decodeHtmlEntities(w.word || '');
  
  wordEl.textContent = srsWordText;
  wordEl.classList.remove('hidden');
  ipaEl.textContent = decodeHtmlEntities(w.ipa || '') || `/${srsWordText}/`;
  const srsSentence = formatCleanSentence(w.example_sentence, srsWordText);
  if (exampleEl) {
    exampleEl.textContent = srsSentence ? `"${srsSentence}"` : '';
    exampleEl.classList.remove('hidden');
  }
  
  if (srsTypingTimeout) {
    clearTimeout(srsTypingTimeout);
    srsTypingTimeout = null;
  }
  
  document.getElementById('srs-typing-zone').classList.add('hidden');
  revealSrsAnswer();
  
  if (userText === correctText) {
    showToast(`🎉 Chính xác! "${w.word}" (+4 điểm ôn tập)`);
    srsTypingTimeout = setTimeout(() => {
      submitSrsReview(4);
    }, 1800);
  } else {
    showToast(`❌ Chưa đúng! Từ vựng đúng: "${w.word}"`);
    srsTypingTimeout = setTimeout(() => {
      submitSrsReview(1);
    }, 3200);
  }
}

// ==========================================
// PREMADE DECKS & ANKI CSV EXPORT
// ==========================================

function exportWordsToCSV() {
  if (!state.words || state.words.length === 0) {
    showToast('Kho từ vựng đang trống, không có dữ liệu để xuất!');
    return;
  }
  
  let csvContent = "Word,Meaning,IPA,Part of Speech,Sentence,CEFR Level,Synonyms,Antonyms,Exam\n";
  
  state.words.forEach(w => {
    const esc = (t) => {
      let val = decodeHtmlEntities(t || '');
      if (/^[=+\-@\t\r]/.test(val)) {
        val = `'${val}`;
      }
      return `"${val.replace(/"/g, '""')}"`;
    };
    const synsStr = Array.isArray(w.synonyms) ? w.synonyms.join(', ') : '';
    const antsStr = Array.isArray(w.antonyms) ? w.antonyms.join(', ') : '';
    const examTags = (Array.isArray(w.exam_refs) ? w.exam_refs : [])
      .filter(r => r && r.deck)
      .map(r => ['Exam', r.deck, r.section].filter(Boolean).join('::'))
      .join(' ');
    csvContent += `${esc(w.word)},${esc(w.meaning_vi)},${esc(w.ipa)},${esc(w.pos)},${esc(w.example_sentence)},${esc(w.cefr_level || 'B1')},${esc(synsStr)},${esc(antsStr)},${esc(examTags)}\n`;
  });
  
  // Thêm BOM \uFEFF để Excel / Anki nhận dạng UTF-8 tiếng Việt chuẩn xác
  const blob = new Blob(["\uFEFF" + csvContent], { type: 'text/csv;charset=utf-8;' });
  const url = URL.createObjectURL(blob);
  const link = document.createElement("a");
  link.setAttribute("href", url);
  link.setAttribute("download", `vocabmaster_export_${new Date().toISOString().slice(0, 10)}.csv`);
  document.body.appendChild(link);
  link.click();
  document.body.removeChild(link);
  URL.revokeObjectURL(url);
  showToast(`✅ Đã xuất thành công ${state.words.length} từ vựng ra file CSV cho Anki!`);
}

let _premadeCloseTimer = null;

function openPremadeDecksModal() {
  if (_premadeCloseTimer) {
    clearTimeout(_premadeCloseTimer);
    _premadeCloseTimer = null;
  }
  captureModalFocusTrigger();
  loadExamDeckTree();
  const modal = document.getElementById('premade-modal');
  if (modal) {
    modal.classList.remove('hidden');
    modal.classList.add('flex');
    refreshIcons(modal);
    setTimeout(() => {
      modal.classList.remove('opacity-0');
      const inner = modal.querySelector('div');
      if (inner) inner.classList.remove('scale-95');
      focusModalSafely(modal);
    }, 10);
  }
}

function closePremadeModal() {
  const modal = document.getElementById('premade-modal');
  if (modal) {
    if (_premadeCloseTimer) {
      clearTimeout(_premadeCloseTimer);
      _premadeCloseTimer = null;
    }
    modal.classList.add('opacity-0');
    const inner = modal.querySelector('div');
    if (inner) inner.classList.add('scale-95');
    _premadeCloseTimer = setTimeout(() => {
      _premadeCloseTimer = null;
      modal.classList.add('hidden');
      modal.classList.remove('flex');
      restoreModalFocusTrigger();
    }, 300);
  }
}

async function loadPremadeDeck(type) {
  let deckWords = [];
  if (type === 'toeic') {
    deckWords = [
      { w: 'accommodate', m: 'đáp ứng, điều chỉnh cho phù hợp', i: '/əˈkɒm.ə.deɪt/', pos: 'verb', s: 'The new hotel was designed to accommodate higher volumes of visitors.' },
      { w: 'negotiation', m: 'sự đàm phán, thương lượng', i: '/nɪˌɡəʊ.ʃiˈeɪ.ʃən/', pos: 'noun', s: 'The contract terms are still under careful negotiation.' },
      { w: 'implement', m: 'triển khai thực hiện', i: '/ˈɪm.plɪ.ment/', pos: 'verb', s: 'The changes to the management system will be implemented next month.' },
      { w: 'revenue', m: 'doanh thu', i: '/ˈrev.ən.juː/', pos: 'noun', s: 'The company reported a substantial increase in annual revenue.' },
      { w: 'strategy', m: 'chiến lược', i: '/ˈstræt.ə.dʒi/', pos: 'noun', s: 'Their marketing strategy involves expanding directly into online channels.' },
      { w: 'agenda', m: 'chương trình nghị sự, lịch trình', i: '/əˈdʒen.də/', pos: 'noun', s: 'There are several important items on today\'s meeting agenda.' },
      { w: 'collaborate', m: 'hợp tác, phối hợp', i: '/kəˈlæb.ə.reɪt/', pos: 'verb', s: 'Two departments agreed to collaborate on the upcoming project.' },
      { w: 'inventory', m: 'hàng tồn kho, bản kiểm kê', i: '/ˈɪn.vən.tɔːr.i/', pos: 'noun', s: 'The warehouse conducts a complete inventory check each quarter.' },
      { w: 'candidate', m: 'ứng viên ứng tuyển', i: '/ˈkæn.dɪ.dət/', pos: 'noun', s: 'She proved to be the most qualified candidate for the position.' },
      { w: 'productive', m: 'có năng suất cao, hiệu quả', i: '/prəˈdʌk.tɪv/', pos: 'adjective', s: 'Employees are significantly more productive in an ergonomic environment.' },
      { w: 'allocate', m: 'phân bổ, chỉ định', i: '/ˈæl.ə.keɪt/', pos: 'verb', s: 'The board decided to allocate more funds to research and development.' },
      { w: 'deadline', m: 'hạn chót hoàn thành', i: '/ˈded.laɪn/', pos: 'noun', s: 'We must submit the quarterly report before Friday\'s deadline.' },
      { w: 'evaluate', m: 'đánh giá, thẩm định', i: '/ɪˈvæl.ju.eɪt/', pos: 'verb', s: 'Managers evaluate team performance at the end of every cycle.' },
      { w: 'reimburse', m: 'hoàn trả chi phí', i: '/ˌriː.ɪmˈbɜːs/', pos: 'verb', s: 'The company will reimburse all approved travel expenses.' },
      { w: 'merchandise', m: 'hàng hóa, sản phẩm thương mại', i: '/ˈmɜː.tʃən.daɪs/', pos: 'noun', s: 'All defective merchandise can be exchanged within thirty days.' },
      { w: 'subsidiary', m: 'công ty con', i: '/səbˈsɪd.i.ər.i/', pos: 'noun', s: 'They opened a new subsidiary in Singapore last autumn.' },
      { w: 'tentative', m: 'dự kiến, tạm thời', i: '/ˈten.tə.tɪv/', pos: 'adjective', s: 'We scheduled a tentative meeting for Tuesday morning.' },
      { w: 'consensus', m: 'sự đồng thuận', i: '/kənˈsen.səs/', pos: 'noun', s: 'The committee reached a consensus on the annual budget.' },
      { w: 'compliance', m: 'sự tuân thủ quy định', i: '/kəmˈplaɪ.əns/', pos: 'noun', s: 'Strict compliance with safety standards is mandatory here.' },
      { w: 'lucrative', m: 'sinh lời cao, béo bở', i: '/ˈluː.krə.tɪv/', pos: 'adjective', s: 'The firm secured a lucrative partnership with an overseas distributor.' }
    ];
  } else if (type === 'oxford') {
    deckWords = [
      { w: 'absolute', m: 'tuyệt đối, hoàn toàn', i: '/ˈæb.sə.luːt/', pos: 'adjective', s: 'I have absolute confidence in her leadership abilities.' },
      { w: 'campaign', m: 'chiến dịch', i: '/kæmˈpeɪn/', pos: 'noun', s: 'The organization launched a nationwide awareness campaign.' },
      { w: 'essential', m: 'thiết yếu, cốt lõi', i: '/ɪˈsen.ʃəl/', pos: 'adjective', s: 'Clean water is essential for sustaining all living organisms.' },
      { w: 'fascinating', m: 'hấp dẫn, lôi cuốn', i: '/ˈfæs.ən.eɪ.tɪŋ/', pos: 'adjective', s: 'The historical documentary offers a fascinating glimpse of ancient culture.' },
      { w: 'guarantee', m: 'bảo đảm, cam kết', i: '/ˌɡær.ənˈtiː/', pos: 'verb', s: 'The manufacturer guarantees the equipment against any defects for two years.' },
      { w: 'frequent', m: 'thường xuyên', i: '/ˈfriː.kwənt/', pos: 'adjective', s: 'Buses offer frequent service between the city center and airport.' },
      { w: 'perspective', m: 'góc nhìn, quan điểm', i: '/pəˈspek.tɪv/', pos: 'noun', s: 'Travelling abroad offers you a completely fresh perspective on life.' },
      { w: 'significant', m: 'đáng kể, quan trọng', i: '/sɪɡˈnɪf.ɪ.kənt/', pos: 'adjective', s: 'There has been a significant improvement in student performance.' },
      { w: 'temporary', m: 'tạm thời', i: '/ˈtem.pər.ər.i/', pos: 'adjective', s: 'The road closure is temporary while repairs are being finished.' },
      { w: 'vulnerable', m: 'dễ bị tổn thương', i: '/ˈvʌl.nər.ə.bəl/', pos: 'adjective', s: 'Small businesses are particularly vulnerable during financial crises.' },
      { w: 'abundant', m: 'dồi dào, phong phú', i: '/əˈbʌn.dənt/', pos: 'adjective', s: 'The region enjoys abundant rainfall throughout the summer season.' },
      { w: 'contemporary', m: 'đương đại, hiện đại', i: '/kənˈtem.pər.ər.i/', pos: 'adjective', s: 'She writes essays on contemporary literature and digital art.' },
      { w: 'demonstrate', m: 'chứng minh, minh họa', i: '/ˈdem.ən.streɪt/', pos: 'verb', s: 'The study clearly demonstrates the link between sleep and memory.' },
      { w: 'enthusiasm', m: 'sự nhiệt huyết, hào hứng', i: '/ɪnˈθjuː.zi.æz.əm/', pos: 'noun', s: 'Students greeted the science fair announcement with great enthusiasm.' },
      { w: 'inevitable', m: 'không thể tránh khỏi', i: '/ɪnˈev.ɪ.tə.bəl/', pos: 'adjective', s: 'Technological change makes continuous learning inevitable.' },
      { w: 'persevere', m: 'kiên trì, bền bỉ', i: '/ˌpɜː.sɪˈvɪər/', pos: 'verb', s: 'Despite early setbacks, she chose to persevere with her research.' },
      { w: 'reluctant', m: 'do dự, miễn cưỡng', i: '/rɪˈlʌk.tənt/', pos: 'adjective', s: 'Many residents were reluctant to support the sudden policy shift.' },
      { w: 'sustainable', m: 'bền vững', i: '/səˈsteɪ.nə.bəl/', pos: 'adjective', s: 'Cities are investing heavily in sustainable public transit.' },
      { w: 'transparent', m: 'minh bạch, trong suốt', i: '/trænsˈpær.ənt/', pos: 'adjective', s: 'Open communication keeps the hiring process fair and transparent.' },
      { w: 'versatile', m: 'đa năng, linh hoạt', i: '/ˈvɜː.sə.taɪl/', pos: 'adjective', s: 'A versatile vocabulary helps you adapt to any conversation.' }
    ];
  }

  closePremadeModal();
  if (!deckWords.length) return;
  showToast(`⏳ Đang nạp ${deckWords.length} từ vựng bộ ${type.toUpperCase()}...`);

  let addedCount = 0;
  try {
    const res = await authFetch('/api/words/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        words: deckWords.map(item => ({
          word: item.w,
          meaning_vi: item.m,
          ipa: item.i,
          pos: item.pos || 'vocabulary',
          example_sentence: item.s
        }))
      })
    });
    if (res.ok) {
      const data = await res.json();
      addedCount = data.saved_count || (data.words ? data.words.length : deckWords.length);
    }
  } catch (e) { console.error(e); }

  await loadWords();
  await loadStats();
  showToast(`🎉 Đã nạp thành công ${addedCount} từ vựng vào kho của bạn!`);
}

// ==========================================
// TAB 7: SMART TRANSLATION & SENTENCE ANALYSIS CONTROLLER (VOCABMASTER PRO)
// ==========================================

const translatorState = {
  lastText: '',
  translation: '',
  extractedWords: [],
  isLoading: false
};

/**
 * Khởi tạo giao diện Tab Dịch thuật & Phân tích câu AI
 */
function initTranslator() {
  const input = document.getElementById('translator-input');
  if (input) {
    if (!input.value.trim()) {
      setTimeout(() => input.focus(), 120);
    }
  }
  refreshIcons(document.getElementById('pane-translator') || document);
}

/**
 * Xóa trắng nội dung nhập và đưa giao diện về trạng thái ban đầu
 */
function clearTranslatorInput() {
  const input = document.getElementById('translator-input');
  if (input) {
    input.value = '';
    input.focus();
  }
  const emptyState = document.getElementById('translator-empty-state');
  const resultContainer = document.getElementById('translator-result-container');
  const loadingState = document.getElementById('translator-loading');
  if (emptyState) emptyState.classList.remove('hidden');
  if (resultContainer) resultContainer.classList.add('hidden');
  if (loadingState) loadingState.classList.add('hidden');
  translatorState.extractedWords = [];
  translatorState.translation = '';
}

/**
 * Nạp câu mẫu theo chủ đề và kích hoạt dịch tự động
 */
function setTranslatorSample(index) {
  const samples = {
    1: "The rapid advancement of artificial intelligence brings unprecedented opportunities and challenges for modern education and workforce development.",
    2: "Global economic volatility requires sustainable financial strategies, continuous innovation, and resilient supply chains to withstand market uncertainties.",
    3: "Empirical evidence demonstrates that spaced repetition significantly enhances long-term retention, cognitive retrieval, and vocabulary acquisition."
  };
  const text = samples[index] || samples[1];
  const input = document.getElementById('translator-input');
  if (input) {
    input.value = text;
  }
  executeSmartTranslation();
}

/**
 * Phát âm đoạn văn bản tiếng Anh nguồn
 */
function speakTranslatorInput() {
  const input = document.getElementById('translator-input');
  const text = input ? input.value.trim() : '';
  if (!text) {
    showToast('Vui lòng nhập văn bản tiếng Anh để nghe phát âm.');
    return;
  }
  speakText(text);
}

/**
 * Phát âm bản dịch tiếng Việt bằng Web Speech Synthesis
 */
function speakTranslatorOutput() {
  const outputEl = document.getElementById('translator-output-text');
  const text = outputEl ? outputEl.textContent.trim() : '';
  if (!text || text === '...') {
    showToast('Chưa có bản dịch tiếng Việt để phát âm.');
    return;
  }
  if ('speechSynthesis' in window) {
    ttsManager.speak(text, 'vi-VN', { webSpeechOnly: true, rate: 0.95 });
  } else {
    showToast('Trình duyệt không hỗ trợ phát âm tiếng Việt.');
  }
}

/**
 * Sao chép bản dịch tiếng Việt vào Clipboard
 */
function copyTranslatorOutput() {
  const outputEl = document.getElementById('translator-output-text');
  const text = outputEl ? outputEl.textContent.trim() : '';
  if (!text || text === '...') {
    showToast('Chưa có nội dung bản dịch để sao chép.');
    return;
  }
  if (navigator.clipboard && navigator.clipboard.writeText) {
    navigator.clipboard.writeText(text).then(() => {
      showToast('📋 Đã sao chép bản dịch vào clipboard!');
    }).catch(() => {
      fallbackCopy(text);
    });
  } else {
    fallbackCopy(text);
  }

  function fallbackCopy(str) {
    const ta = document.createElement('textarea');
    ta.value = str;
    ta.style.position = 'fixed';
    ta.style.opacity = '0';
    document.body.appendChild(ta);
    ta.select();
    document.execCommand('copy');
    document.body.removeChild(ta);
    showToast('📋 Đã sao chép bản dịch!');
  }
}

/**
 * Thực thi dịch thông minh qua API POST /api/translate-smart
 * Kèm cơ chế Fallback Zero-Fail tự động qua Offline 108K Dict & /api/translate
 */
async function executeSmartTranslation() {
  const input = document.getElementById('translator-input');
  const rawText = input ? input.value.trim() : '';
  if (!rawText) {
    showToast('Vui lòng nhập câu hoặc đoạn văn tiếng Anh cần dịch.');
    if (input) input.focus();
    return;
  }

  const { signal, seq } = beginAsyncFlow('smartTranslation');
  translatorState.isLoading = true;

  const emptyState = document.getElementById('translator-empty-state');
  const loadingState = document.getElementById('translator-loading');
  const resultContainer = document.getElementById('translator-result-container');
  const outputText = document.getElementById('translator-output-text');
  const notesBox = document.getElementById('translator-notes-box');
  const notesEl = document.getElementById('translator-notes');

  if (emptyState) emptyState.classList.add('hidden');
  if (resultContainer) resultContainer.classList.add('hidden');
  if (loadingState) loadingState.classList.remove('hidden');
  refreshIcons(document.getElementById('pane-translator') || document);

  let translation = '';
  let vocabList = [];
  let notes = '';
  let engineUsed = 'offline';
  let aiProviderUsed = state.aiProvider;
  let aiModelUsed = state.aiModel;
  let aiWarning = '';

  try {
    const fetchHeaders = {
      'Content-Type': 'application/json',
      ...buildAiHeaders()
    };
    const payload = {
      text: rawText,
      source_lang: 'en',
      target_lang: 'vi',
      provider: state.aiProvider,
      model: state.aiModel || (AI_PROVIDERS_CONFIG[state.aiProvider] || AI_PROVIDERS_CONFIG.gemini).defaultModel,
      base_url: state.aiProvider === 'custom' ? state.aiBaseUrl : ''
    };

    const res = await authFetch('/api/translate-smart', {
      method: 'POST',
      headers: fetchHeaders,
      body: JSON.stringify(payload),
      signal
    });

    if (res.ok) {
      const data = await res.json();
      if (!isFlowCurrent('smartTranslation', seq)) return;
      translation = data.translated_text || data.translation || data.meaning_vi || '';
      vocabList = data.vocabulary || data.words || data.extracted_vocabs || [];
      notes = data.notes || data.grammar_notes || '';
      engineUsed = data.engine || 'offline';
      aiProviderUsed = data.ai_provider || state.aiProvider;
      aiModelUsed = data.ai_model || state.aiModel;
      aiWarning = data.ai_warning || '';
    } else {
      throw new Error(`HTTP ${res.status}`);
    }
  } catch (err) {
    if ((err && err.name === 'AbortError') || !isFlowCurrent('smartTranslation', seq)) return;
    console.warn('POST /api/translate-smart failed, activating resilient fallback cascade:', err);

    // Fallback 1: Thử gọi GET /api/translate cho câu/đoạn
    try {
      const fbRes = await authFetch(`/api/translate?word=${encodeURIComponent(rawText)}`, { signal });
      if (fbRes.ok) {
        const fbData = await fbRes.json();
        if (!isFlowCurrent('smartTranslation', seq)) return;
        if (fbData.meaning_vi && fbData.meaning_vi.toLowerCase().trim() !== rawText.toLowerCase().trim()) {
          translation = fbData.meaning_vi;
        }
      }
    } catch (fbErr) {
      if (fbErr && fbErr.name === 'AbortError') return;
      console.warn('Fallback GET /api/translate failed:', fbErr);
    }
  }

  if (!isFlowCurrent('smartTranslation', seq)) return;

  // Fallback 2: Nếu danh sách từ vựng bóc tách rỗng, tự động trích xuất các từ quan trọng qua 108K Dict
  if (!vocabList || vocabList.length === 0) {
    vocabList = await extractVocabFallbackFromText(rawText, signal);
    if (!isFlowCurrent('smartTranslation', seq)) return;
  }

  // Nếu vẫn chưa có bản dịch hoàn chỉnh, kết hợp nghĩa các từ vựng chính
  if (!translation) {
    if (vocabList.length > 0) {
      translation = `[Bản dịch phân tích]: ${vocabList.map(v => `${v.word}: ${v.meaning_vi}`).slice(0, 4).join('; ')}`;
    } else {
      translation = 'Không thể kết nối máy chủ dịch thuật. Vui lòng kiểm tra lại kết nối mạng.';
    }
  }

  // Cập nhật badge động ở header Translator
  const translatorBadge = document.getElementById('translator-engine-badge');
  if (translatorBadge) {
    const pCfg = AI_PROVIDERS_CONFIG[normalizeAiProvider(aiProviderUsed)];
    const pLabel = (pCfg && pCfg.label) || aiProviderUsed;
    setBadgeLabel(
      translatorBadge,
      engineUsed === 'ai' ? `${pLabel} (${aiModelUsed}) + 108K Dict` : 'Smart Context + 108K Dict'
    );
  }

  if (aiWarning) {
    showToast(`⚠️ ${aiWarning}`);
  }

  // Lưu trạng thái phiên dịch
  translatorState.lastText = rawText;
  translatorState.translation = translation;
  translatorState.extractedWords = vocabList;
  translatorState.isLoading = false;

  // Hiển thị kết quả ra DOM
  if (loadingState) loadingState.classList.add('hidden');
  if (resultContainer) resultContainer.classList.remove('hidden');

  if (outputText) {
    outputText.textContent = cleanVietnamese(translation);
  }

  if (notes && notes.trim() && notesBox && notesEl) {
    notesEl.textContent = notes;
    notesBox.classList.remove('hidden');
  } else if (notesBox) {
    notesBox.classList.add('hidden');
  }

  // Render danh sách thẻ từ vựng bóc tách
  renderTranslatorVocabGrid(vocabList, rawText);

  refreshIcons(document.getElementById('pane-translator') || document);
}

/**
 * Trích xuất từ vựng dự phòng trực tiếp từ văn bản bằng bộ lọc stopwords và tra cứu song song 108K dict
 */
async function extractVocabFallbackFromText(text, signal = undefined) {
  if (!text) return [];
  const tokens = text.match(/\b[a-zA-Z]+(?:[-'][a-zA-Z]+)*\b/g) || [];
  const stopwords = new Set([
    'the','and','is','are','was','were','in','on','at','to','for','with','of','a','an',
    'by','from','that','this','these','those','it','its','as','or','be','has','have','had',
    'can','could','will','would','shall','should','may','might','must','do','does','did',
    'so','if','than','then','too','very','more','most','some','any','no','not','all','both',
    'we','you','they','he','she','i','my','your','their','our','his','her'
  ]);

  const uniqueWords = [];
  const seen = new Set();
  for (const raw of tokens) {
    const w = normalizeLookupWord(raw).toLowerCase();
    if (w.length >= 3 && !stopwords.has(w) && !seen.has(w)) {
      seen.add(w);
      uniqueWords.push(w);
      if (uniqueWords.length >= 12) break;
    }
  }

  const results = [];
  const lookups = uniqueWords.map(async (word) => {
    try {
      if (translateCache.has(word)) {
        return translateCache.get(word);
      }
      const res = await authFetch(`/api/translate?word=${encodeURIComponent(word)}`, { signal });
      if (res.ok) {
        const data = await res.json();
        translateCache.set(word, data);
        return data;
      }
    } catch (e) {
      return null;
    }
    return null;
  });

  const resolved = await Promise.all(lookups);
  for (let i = 0; i < resolved.length; i++) {
    const data = resolved[i];
    const originalWord = uniqueWords[i];
    if (data && data.meaning_vi && data.meaning_vi.toLowerCase().trim() !== originalWord) {
      results.push({
        word: data.word || originalWord,
        ipa: data.ipa || `/${originalWord}/`,
        pos: data.pos || 'vocabulary',
        meaning_vi: cleanVietnamese(data.meaning_vi),
        cefr_level: data.cefr_level || (originalWord.length > 7 ? 'B2' : 'B1'),
        example_sentence: data.example_sentence || text
      });
    }
  }
  return results;
}

/**
 * Render lưới thẻ từ vựng bóc tách trọng tâm
 */
function renderTranslatorVocabGrid(vocabList, contextSentence) {
  const grid = document.getElementById('translator-vocab-grid');
  const countEl = document.getElementById('translator-vocab-count');
  if (!grid) return;

  if (countEl) {
    countEl.textContent = `${vocabList.length} từ`;
  }

  if (vocabList.length === 0) {
    grid.innerHTML = `
      <div class="col-span-full py-8 text-center text-xs text-slate-400 dark:text-zinc-500 italic">
        Không phát hiện từ vựng học thuật phức tạp hoặc tất cả đều là từ giao tiếp cơ bản.
      </div>
    `;
    return;
  }

  const savedSet = new Set((state.words || []).map(w => w.word.toLowerCase()));

  grid.innerHTML = vocabList.map((item, idx) => {
    const cleanWord = (item.word || '').trim();
    const isSaved = savedSet.has(cleanWord.toLowerCase());
    const cefr = item.cefr_level || (cleanWord.length > 7 ? 'B2' : 'B1');
    const safeWord = escapeHtml(cleanWord);
    const safeIpa = escapeHtml(item.ipa || `/${cleanWord}/`);
    const safePos = escapeHtml(item.pos || 'word');
    const safeMeaning = escapeHtml(cleanVietnamese(item.meaning_vi || cleanWord));
    const safeEx = escapeHtml(item.example_sentence || contextSentence || '');

    return `
      <div class="extracted-vocab-card uiv-glass-card uiv-tilt-card bg-slate-50/70 dark:bg-zinc-900/60 p-4 rounded-2xl border border-slate-200/80 dark:border-zinc-800 transition hover:shadow-md flex flex-col justify-between space-y-3 group">
        <div>
          <div class="flex items-center justify-between gap-2 mb-1.5">
            <div class="flex items-center space-x-2 min-w-0">
              <span class="font-black text-base text-slate-800 dark:text-zinc-100 truncate">${safeWord}</span>
              <button type="button" onclick="speakTranslatorWordByIndex(${idx})" class="text-indigo-600 hover:text-indigo-800 dark:text-indigo-400 p-1 rounded-lg hover:bg-indigo-50 dark:hover:bg-indigo-950/40 transition cursor-pointer" title="Phát âm" aria-label="Phát âm ${safeWord}">
                <i data-lucide="volume-2" class="w-3.5 h-3.5"></i>
              </button>
            </div>
            <span class="cefr-badge text-[10px] font-black px-2 py-0.5 rounded-md uppercase font-mono">${escapeHtml(cefr)}</span>
          </div>

          <div class="flex items-center space-x-2 text-xs text-slate-400 dark:text-zinc-400 font-mono mb-2">
            <span>${safeIpa}</span>
            <span>&bull;</span>
            <span class="italic text-indigo-600 dark:text-indigo-400 font-sans">${safePos}</span>
          </div>

          <p class="text-sm font-semibold text-slate-700 dark:text-zinc-200 leading-snug line-clamp-2">
            ${safeMeaning}
          </p>
        </div>

        <div class="pt-2 border-t border-slate-200/50 dark:border-zinc-800/60">
          <button type="button" 
                  id="btn-save-extracted-${idx}" 
                  onclick="saveTranslatorWordByIndex(this, ${idx})" 
                  class="btn-add-extracted w-full py-2 px-3 rounded-xl text-xs font-bold transition flex items-center justify-center space-x-1.5 cursor-pointer ${isSaved ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 cursor-default' : 'bg-white dark:bg-zinc-800 hover:bg-indigo-600 hover:text-white text-slate-700 dark:text-zinc-200 border border-slate-200 dark:border-zinc-700 shadow-sm'}" 
                  ${isSaved ? 'disabled' : ''}>
            <i data-lucide="${isSaved ? 'check' : 'bookmark-plus'}" class="w-3.5 h-3.5"></i>
            <span>${isSaved ? 'Đã trong kho' : '+ Thêm vào thẻ nhớ'}</span>
          </button>
        </div>
      </div>
    `;
  }).join('');
}

/**
 * Phát âm từ vựng bóc tách an toàn thông qua numeric index
 */
function speakTranslatorWordByIndex(idx) {
  const item = (translatorState.extractedWords || [])[idx];
  if (item && item.word) {
    speakText(item.word);
  }
}

/**
 * 1-click lưu từ vựng bóc tách an toàn thông qua numeric index
 */
async function saveTranslatorWordByIndex(btnEl, idx) {
  const item = (translatorState.extractedWords || [])[idx];
  if (!item || !item.word) return;
  await saveTranslatorWordToDeck(
    btnEl,
    item.word,
    item.meaning_vi,
    item.ipa,
    item.pos,
    item.example_sentence,
    item.cefr_level
  );
}

/**
 * 1-click lưu từ vựng bóc tách vào kho Flashcards
 */
async function saveTranslatorWordToDeck(btn, word, meaning_vi, ipa, pos, example_sentence, cefr_level) {
  if (!word) return;
  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word,
        meaning_vi: cleanVietnamese(meaning_vi || word),
        ipa: ipa || `/${word}/`,
        pos: pos || 'word',
        example_sentence: example_sentence || `Trong đoạn văn dịch AI`,
        cefr_level: cefr_level || 'B1'
      })
    });
    if (res.ok) {
      if (btn) {
        btn.disabled = true;
        btn.className = 'btn-add-extracted w-full py-2 px-3 rounded-xl text-xs font-bold flex items-center justify-center space-x-1.5 bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 cursor-default';
        btn.innerHTML = '<i data-lucide="check" class="w-3.5 h-3.5"></i><span>Đã lưu vào kho</span>';
        refreshIcons(btn);
      }
      showToast(`Đã lưu "${word}" vào Flashcards!`);
      await loadWords();
      await loadStats();
      thesaurusCache.clear();
    } else {
      showToast('Lỗi khi lưu từ');
    }
  } catch (err) {
    showToast('Lỗi kết nối khi lưu từ');
  }
}

/**
 * Lưu toàn bộ danh sách từ vựng bóc tách vào Flashcards
 */
async function saveAllTranslatorWordsToDeck() {
  const words = translatorState.extractedWords || [];
  if (words.length === 0) {
    showToast('Không có từ vựng nào để lưu.');
    return;
  }

  const savedSet = new Set((state.words || []).map(w => w.word.toLowerCase()));
  const unSaved = words.filter(w => !savedSet.has((w.word || '').toLowerCase()));

  if (unSaved.length === 0) {
    showToast('Tất cả các từ trong danh sách đã có trong kho từ vựng!');
    return;
  }

  let savedCount = 0;
  const payloadWords = unSaved.map((item) => ({
    word: item.word,
    meaning_vi: cleanVietnamese(item.meaning_vi || item.word),
    ipa: item.ipa || `/${item.word}/`,
    pos: item.pos || 'vocabulary',
    example_sentence: item.example_sentence || translatorState.lastText || '',
    cefr_level: item.cefr_level || 'B1',
  }));

  try {
    for (let i = 0; i < payloadWords.length; i += 50) {
      const chunk = payloadWords.slice(i, i + 50);
      const res = await authFetch('/api/words/batch', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ words: chunk }),
      });
      if (res.ok) {
        const data = await res.json().catch(() => ({}));
        savedCount += Number(data.saved_count) || chunk.length;
      }
    }
  } catch (e) {
    console.error('Batch save translator words failed:', e);
  }

  showToast(`🎉 Đã lưu thành công ${savedCount}/${unSaved.length} từ vựng vào Flashcards!`);
  await loadWords();
  await loadStats();
  thesaurusCache.clear();

  // Cập nhật lại giao diện lưới thẻ để đánh dấu đã lưu
  renderTranslatorVocabGrid(words, translatorState.lastText);
  refreshIcons(document.getElementById('translator-vocab-grid'));
}

// ==========================================
// TOPIC VOCABULARY SEARCH CONTROLLER
// ==========================================

const topicSearchState = {
  items: [],
  selected: new Set(),
  isLoading: false,
};

function toggleTopicClearBtn(val) {
  const btn = document.getElementById('topic-btn-clear');
  if (btn) btn.classList.toggle('hidden', !(val && val.trim().length > 0));
}

function clearTopicInput() {
  const input = document.getElementById('topic-search-input');
  if (input) {
    input.value = '';
    input.focus();
  }
  toggleTopicClearBtn('');
}

function quickTopicSearch(topic) {
  const input = document.getElementById('topic-search-input');
  if (input) {
    input.value = topic;
    toggleTopicClearBtn(topic);
  }
  executeTopicSearch();
}

async function executeTopicSearch() {
  const input = document.getElementById('topic-search-input');
  const q = (input?.value || '').trim();
  if (!q) {
    showToast('Vui lòng nhập chủ đề tiếng Anh hoặc tiếng Việt.');
    if (input) input.focus();
    return;
  }

  const pos = document.getElementById('topic-pos-filter')?.value || '';
  const cefrOnly = !!document.getElementById('topic-cefr-only')?.checked;

  const emptyEl = document.getElementById('topic-empty-state');
  const loadingEl = document.getElementById('topic-loading-state');
  const noResEl = document.getElementById('topic-no-results');
  const wrapEl = document.getElementById('topic-results-wrap');
  const metaEl = document.getElementById('topic-result-meta');

  if (emptyEl) emptyEl.classList.add('hidden');
  if (noResEl) noResEl.classList.add('hidden');
  if (wrapEl) wrapEl.classList.add('hidden');
  if (loadingEl) loadingEl.classList.remove('hidden');
  if (metaEl) metaEl.textContent = '';

  const { signal, seq } = beginAsyncFlow('topicSearch');
  topicSearchState.isLoading = true;
  topicSearchState.selected.clear();
  updateTopicBatchBtn();

  try {
    const params = new URLSearchParams({
      q,
      pos,
      cefr_only: cefrOnly ? 'true' : 'false',
      limit: '40',
    });
    const res = await authFetch(`/api/topics/search?${params.toString()}`, { signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    const data = await res.json();
    if (!isFlowCurrent('topicSearch', seq)) return;
    topicSearchState.items = Array.isArray(data.items) ? data.items : [];

    if (loadingEl) loadingEl.classList.add('hidden');
    if (topicSearchState.items.length === 0) {
      if (noResEl) noResEl.classList.remove('hidden');
      if (metaEl) metaEl.textContent = '0 kết quả';
      return;
    }

    const modeLabel = data.mode === 'hybrid' ? 'Kho 208k + Ngữ nghĩa' : 'Kho 208k Offline';
    const resolvedNote = data.resolved_en && data.resolved_en.toLowerCase() !== q.toLowerCase()
      ? ` · "${data.resolved_en}"`
      : '';
    if (metaEl) metaEl.textContent = `${topicSearchState.items.length} từ (${modeLabel}${resolvedNote})`;

    renderTopicResults();
    if (wrapEl) wrapEl.classList.remove('hidden');
  } catch (err) {
    if (err && err.name === 'AbortError') return;
    if (!isFlowCurrent('topicSearch', seq)) return;
    if (loadingEl) loadingEl.classList.add('hidden');
    if (noResEl) noResEl.classList.remove('hidden');
    showToast('Không thể tìm kiếm chủ đề lúc này.');
  } finally {
    if (isFlowCurrent('topicSearch', seq)) {
      topicSearchState.isLoading = false;
    }
  }
}

function renderTopicResults() {
  const listEl = document.getElementById('topic-results-list');
  const selectAllEl = document.getElementById('topic-select-all');
  if (!listEl) return;
  if (selectAllEl) selectAllEl.checked = false;

  listEl.innerHTML = topicSearchState.items.map((item, idx) => {
    const wordSafe = escapeHtml(item.word || '');
    const ipaSafe = item.ipa ? escapeHtml(item.ipa) : '';
    const posSafe = escapeHtml(item.pos || 'vocabulary');
    const cefrSafe = item.cefr_level ? escapeHtml(item.cefr_level) : '';
    const meaningSafe = escapeHtml(item.meaning_vi || '');
    const isSaved = !!item.is_saved;
    const isChecked = topicSearchState.selected.has(idx);

    return `
      <div class="px-5 py-3.5 flex items-start sm:items-center justify-between gap-4 hover:bg-slate-50/70 dark:hover:bg-zinc-900/50 transition-colors">
        <div class="flex items-start sm:items-center gap-3.5 min-w-0 flex-1">
          <input type="checkbox" ${isSaved ? 'disabled' : ''} ${isChecked ? 'checked' : ''} onchange="toggleTopicWordSelect(${idx}, this.checked)" class="mt-1 sm:mt-0 rounded border-slate-300 dark:border-zinc-700 text-indigo-600 focus:ring-indigo-500 disabled:opacity-30 cursor-pointer" aria-label="Chọn từ ${wordSafe}">
          <div class="min-w-0 flex-1">
            <div class="flex items-center flex-wrap gap-x-2.5 gap-y-1">
              <button type="button" onclick="openTopicWordInThesaurus(${idx})" class="text-base font-bold text-slate-900 dark:text-zinc-100 hover:text-indigo-600 dark:hover:text-indigo-400 transition-colors cursor-pointer text-left">${wordSafe}</button>
              <button type="button" onclick="speakTopicWord(${idx})" class="p-1 text-slate-400 hover:text-indigo-600 dark:text-zinc-500 dark:hover:text-indigo-400 rounded-lg transition-colors cursor-pointer" title="Nghe phát âm" aria-label="Nghe phát âm ${wordSafe}">
                <i data-lucide="volume-2" class="w-4 h-4"></i>
              </button>
              ${ipaSafe ? `<span class="text-xs font-mono text-slate-500 dark:text-indigo-300/80">${ipaSafe}</span>` : ''}
              <span class="text-xs font-medium text-slate-500 dark:text-zinc-400">${posSafe}${cefrSafe ? ` · ${cefrSafe}` : ''}</span>
            </div>
            <p class="text-sm text-slate-700 dark:text-zinc-300 mt-0.5 leading-snug">${meaningSafe}</p>
          </div>
        </div>
        <button type="button" onclick="saveSingleTopicWord(${idx})" ${isSaved ? 'disabled' : ''} class="flex-shrink-0 px-3.5 py-1.5 rounded-xl text-xs font-bold transition-colors cursor-pointer ${isSaved ? 'bg-emerald-50 dark:bg-emerald-950/40 text-emerald-700 dark:text-emerald-300 border border-emerald-200 dark:border-emerald-800 cursor-default' : 'bg-indigo-50 hover:bg-indigo-600 text-indigo-700 hover:text-white dark:bg-indigo-950/60 dark:hover:bg-indigo-600 dark:text-indigo-300 dark:hover:text-white'}">
          ${isSaved ? 'Đã lưu' : '+ Lưu'}
        </button>
      </div>
    `;
  }).join('');

  refreshIcons(listEl);
  updateTopicBatchBtn();
}

function toggleTopicWordSelect(idx, checked) {
  if (checked) {
    topicSearchState.selected.add(idx);
  } else {
    topicSearchState.selected.delete(idx);
  }
  updateTopicBatchBtn();
}

function toggleSelectAllTopicWords(checked) {
  topicSearchState.selected.clear();
  if (checked) {
    topicSearchState.items.forEach((it, idx) => {
      if (!it.is_saved) topicSearchState.selected.add(idx);
    });
  }
  renderTopicResults();
  const selectAllEl = document.getElementById('topic-select-all');
  if (selectAllEl) selectAllEl.checked = checked;
}

function updateTopicBatchBtn() {
  const btn = document.getElementById('topic-save-selected-btn');
  if (!btn) return;
  const n = topicSearchState.selected.size;
  btn.disabled = n === 0;
  btn.textContent = `Lưu đã chọn (${n})`;
}

function speakTopicWord(idx) {
  const item = topicSearchState.items[idx];
  if (item && item.word) speakText(item.word);
}

function openTopicWordInThesaurus(idx) {
  const item = topicSearchState.items[idx];
  if (!item || !item.word) return;
  switchTab('thesaurus');
  quickThesaurusLookup(item.word);
}

async function saveSingleTopicWord(idx) {
  const item = topicSearchState.items[idx];
  if (!item || item.is_saved) return;
  try {
    const res = await authFetch('/api/words/manual', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        word: item.word,
        meaning_vi: item.meaning_vi,
        ipa: item.ipa || '',
        pos: item.pos || 'vocabulary',
        example_sentence: item.example_sentence || '',
        cefr_level: item.cefr_level || 'B1',
      }),
    });
    if (res.ok) {
      item.is_saved = true;
      topicSearchState.selected.delete(idx);
      renderTopicResults();
      showToast(`Đã lưu "${item.word}" vào Flashcards!`);
      await loadWords();
      await loadStats();
    } else {
      showToast('Không thể lưu từ vựng này.');
    }
  } catch (e) {
    showToast('Lỗi kết nối khi lưu từ.');
  }
}

async function saveSelectedTopicWords() {
  const indices = Array.from(topicSearchState.selected);
  const toSave = indices
    .map(i => topicSearchState.items[i])
    .filter(it => it && !it.is_saved)
    .slice(0, 50);

  if (toSave.length === 0) return;

  try {
    const res = await authFetch('/api/words/batch', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({
        words: toSave.map(it => ({
          word: it.word,
          meaning_vi: it.meaning_vi,
          ipa: it.ipa || '',
          pos: it.pos || 'vocabulary',
          example_sentence: it.example_sentence || '',
          cefr_level: it.cefr_level || 'B1',
        })),
      }),
    });
    if (res.ok) {
      const data = await res.json();
      indices.forEach(i => {
        if (topicSearchState.items[i]) topicSearchState.items[i].is_saved = true;
      });
      topicSearchState.selected.clear();
      renderTopicResults();
      const count = data.saved_count || toSave.length;
      showToast(`🎉 Đã lưu ${count} từ vựng vào Flashcards!`);
      await loadWords();
      await loadStats();
    } else {
      showToast('Lỗi khi lưu danh sách từ.');
    }
  } catch (e) {
    showToast('Lỗi kết nối khi lưu danh sách từ.');
  }
}
