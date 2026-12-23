# Implementation Notes — Vocab Import, Smart Deck, Cloze & Trap Quiz

## Task 0 — Baseline & Initial State

- **Branch:** `feat/exam-deck-trap-quiz` (cut from `main` at `276046e`).
- **Working tree before implementation:** Contained untracked `tests/fixtures/unit5_exam.docx` (verified identical byte-for-byte with the uploaded sample fixture) and `vocab.db.bak_before_exam` (backup of `vocab.db`). Neither was stashed or reset.
- **Baseline pytest run:** `354 passed, 2 warnings in 119.64s` (0 failures). Saved tail to `/tmp/exam_baseline.txt`.
- **Fixture sanity check:** `tests/fixtures/unit5_exam.docx` has `1133` non-empty paragraphs, `0` tables, `223` entries matching `HEAD_RE`, `223` unique lowercase headwords.

## Task 1 — Data Layer & General Import Adapters

1. **Task 1.3 (`app/parsers.py` untouched):** Running `extract_text_from_docx` on `tests/fixtures/unit5_exam.docx` produced all `223/223` lines matching `HEAD_RE`. Therefore `app/parsers.py` was **not** modified. In `app/main.py::upload_document`, `ImportSource.lines` is built from `raw_text.splitlines()` *before* `clean_text()` (which collapses multiple spaces into one).
2. **`also_in` slug normalization (`streamline` & cross-exam refs):** Spec 1.1 (L143, L148), 1.2 (L156), and 1.4 (L247) specify that `also_in` stores mapped deck slugs (`Đề 03` → `"503"` when all file decks follow the `50x` pattern) so `cross_exam_count` unions `{ref.deck}` with `ref.also_in`. Spec 1.6 (L277) informally mentioned `also_in chứa Đề 03`. We followed the canonical schema (mapping `Đề 03` → `"503"` in `also_in`), ensuring `cross_exam_count` deduplicates accurately.
3. **Offline-first `example_vi`:** Per Rule 7 (offline tests, best-effort translation) and Task 4.3 performance targets, structured upload does not perform blocking network calls to Google Translate by default; it preserves any `example_vi` supplied by the source file.
4. **Deck slug preservation:** Clean compact ASCII slugs without spaces (e.g., `IELTS-W1`, `501`) keep their original casing; titles with spaces or diacritics (e.g., `Lesson 3`, `Unit 6`) are slugified to lowercase hyphenated slugs (`lesson-3`, `unit-6`) matching `^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,29}$`.

## Task 2 — Smart Deck & Collocation Cloze

1. **SQLite `json_each` filtering:** Combined `deck` + `section` filters evaluate both `json_extract(j.value, '$.deck') = ?` and `json_extract(j.value, '$.section') = ?` on the **same** `json_each` row `j`. All queries are 100% parameterized and pass `test_security_redteam.py::test_ast_audit_parameterization_compliance`.
2. **Empty query params:** Empty string values for optional query params (`deck=&section=&group=`) are treated as omitted (required by Task 3.2 URL format), while non-empty invalid strings strictly return HTTP `422`.
3. **Collocation Cloze (`phr.v` vs `STOP`):** For `phr.v` entries (such as `culminate in` and `interfere with`), the last token is intentionally blanked to test the phrasal-verb particle per Spec 2.3 (L352), even when the particle (`in`) is in `CLOZE_STOP`. All `n.p`, `adj.p`, `v.p`, and `idiom` entries exclude `CLOZE_STOP`.
4. **Live server smoke check:** Verified on `uvicorn` port `8765` with isolated `VOCAB_DATA_DIR`: uploading `tests/fixtures/unit5_exam.docx` imported 223 words via `exam_card` adapter, and `GET /api/decks/tree` returned 3 decks and 9 sections whose `total` sum equals `223`.

## Task 3 — Trap Quiz (`CLOSEST / OPPOSITE`)

1. **Backward-compatible `update_srs_review`:** Added an optional `trap_type: str = ""` parameter to `update_srs_review` (default `""`) rather than issuing a second `UPDATE` query, keeping the review + log write atomic in one SQLite transaction and preserving all existing call signatures.
2. **Pre-indexed distractor lookup:** `generate_trap_quiz_batch` pre-indexes pool synonyms/antonyms by `(deck, section, pos_raw)`, `(deck, section)`, `(deck, pos_raw)`, `(deck)`, `(pos_raw)`, and global pool so 40 questions build well under the 150 ms budget while keeping `build_trap_question` clean for standalone unit testing.
3. **Real exam questions:** Built via `build_real_exam_questions` for `exam_role in {'answer_syn', 'answer_ant'}` entries whose `exam_anchor` exists in the pool, prioritizing same-deck same-question `distractor` entries as distractors and never exposing `exam_note` text in `stem_html` or `options`.

## Task 4 — Stats, Anki Export, Optional Enrich & Performance

1. **Anki CSV `Exam` tag format:** Appended `Synonyms`, `Antonyms`, `Exam` columns at the end of `exportWordsToCSV()`. To obey Rule 10 (no hardcoded `Unit5`/`501`/`reading1` in `app/`), tags are generated dynamically from `exam_refs` as `Exam::<deck>::<section>` (or `Exam::<deck>` if no section).
2. **Optional thesaurus enrichment:** `POST /api/words/enrich-thesaurus` is strictly opt-in (off by default; button shown in the import report modal only when `trap_ready < total`), validates `deck` and `1 <= limit <= 50`, only populates empty `synonyms`/`antonyms`, and marks `"enriched": "thesaurus"` on the matching `exam_refs` entry.
3. **Performance verified:** Parsing `tests/fixtures/unit5_exam.docx` runs well under `1.0 s`, and `GET /api/quiz/trap?mode=mixed&count=40` runs well under `150 ms` (verified in `test_exam_quiz.py::test_performance_parse_and_trap_quiz_40`).

## Rollback Instructions

- **Code rollback:** `git checkout main` (branch `feat/exam-deck-trap-quiz` has isolated per-task commits and is not pushed).
- **Database rollback:** `cp vocab.db.bak_before_exam vocab.db`.
- **Schema compatibility:** All DB migrations use only `ALTER TABLE ... ADD COLUMN` with safe defaults (`'[]'`, `''`, `1`). Older application versions ignore the extra columns safely.


---

## Hardening Render

- **Branch:** `fix/hardening-render` (cut from `feat/exam-deck-trap-quiz` at `25a9e3a`).
- **Working tree preservation:** `run.sh` (deleted) and `vocab.db.bak_before_exam` (untracked) left untouched per user rule.
- **User decisions recorded:**
  - `render.yaml`: keep `plan: free` (with startup warning when `VOCAB_DATA_DIR` is not on a persistent disk).
  - `run.sh`: leave untouched on working tree (do not stage deletion, do not restore).

### Phase 1 — Security, Data Loss & Broken Learning Flows

1. **P1.1 — Frontend XSS, `bgUrl` allowlist & CSV formula injection**: **Đã sửa**
   - **Files:** `app/static/app.js`, `app/static/index.html`
   - **Details:** Enforced `['pdf', 'docx', 'txt', 'csv']` extension allowlist and `escapeHtml(ext.toUpperCase())` in `setSelectedUploadFile`; escaped `cefr` in `renderTranslatorVocabGrid`; validated `state.bgUrl` via `isValidBgUrl()` (`/static/`, `/uploads/`, `https://` only, rejecting quotes/parens/backslashes/whitespace/control chars) in `applyBackgroundDOM` and inline head loader; prefixed `'` on cells starting with `=`, `+`, `-`, `@`, `\t`, `\r` in `exportWordsToCSV`.
   - **Tests:** `test_security_redteam.py::TestRedTeamXSS::test_frontend_js_escaping_audit`, `node --check app/static/app.js`, browser verification (375px & 1440px).
2. **P1.2 — `clearAllWords` global count & filter reset**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** Fetches `/api/stats` for global word count instead of `state.words.length`; confirmation dialog explicitly states deleting the entire database across all decks/filters; resets `state.examFilter` + `examDeckSearch` and awaits `loadExamDeckTree()` after deletion.
   - **Tests:** `node --check app/static/app.js`, `test_e2e_vocabmaster.py::TestTier3CrossFeatureCombinations::test_t3_09_clear_all_words_cascades_reviews`.
3. **P1.3 — `renderSrsCard` Cloze prompt & `#srs-example` visibility**: **Đã sửa**
   - **Files:** `app/static/app.js`, `app/static/index.html`
   - **Details:** Reset block always removes `hidden` from `#srs-example`; added `#srs-cloze-prompt` (`#srs-cloze-sentence`, `#srs-cloze-meaning`) inside visible `#srs-typing-zone` in `cloze` mode.
   - **Tests:** Browser DOM verification (`#srs-typing-zone #srs-cloze-prompt` count = 1, 0 console errors).
4. **P1.4 — Flashcard Space double-flip guard**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** `handleGlobalKeydown` returns early when `e.defaultPrevented` is true or target/activeElement matches interactive controls (`button`, `a[href]`, `[role="button"]`, `[role="tab"]`, `input`, `textarea`, `select`, `[contenteditable="true"]`).
   - **Tests:** `node --check app/static/app.js`, browser verification.
5. **P1.5 — Thesaurus sibling `#thesaurus-error-state`**: **Đã sửa**
   - **Files:** `app/static/index.html`, `app/static/app.js`
   - **Details:** Added sibling `<div id="thesaurus-error-state" class="hidden"></div>` next to `#thesaurus-result-container` and toggled `.hidden` without overwriting `#thesaurus-result-container.innerHTML`, preserving child nodes and event delegation after errors.
   - **Tests:** Browser DOM verification (`#thesaurus-error-state ~ #thesaurus-result-container` count = 1).
6. **P1.6 — Reader hyphenated word regex**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** Updated Reader word regex to `/^[a-zA-Z]+(?:['-][a-zA-Z]+)*$/` so hyphenated words are clickable while standalone punctuation is ignored.
   - **Tests:** `node --check app/static/app.js`.
7. **P1.7 — IME-safe `onExamDeckSearchInput`**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** Updates `<select id="exam-deck-select">` `<option>` items in-place via `buildExamDeckSelectOptionsHtml()` without recreating `<input id="exam-deck-search">`, preserving Telex/VNI IME composition.
   - **Tests:** `node --check app/static/app.js`.
8. **P1.8 — Fill-in-blank `+'e'` removal & bounded non-repeating queue**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** Removed `(input + 'e' === target) || (input === target + 'e')` from `checkFillAnswer`; replaced random sampling with a Fisher-Yates shuffled `state.fillQuestions` queue bounded by `pool.length` without word repeats.
   - **Tests:** `node --check app/static/app.js`.
9. **P1.9 — Frontend API key & `ai_base_url` header-only hygiene**: **Đã sửa**
   - **Files:** `app/static/app.js`
   - **Details:** Removed `ai_base_url` from `searchThesaurus` query string (sent via `X-AI-Base-Url` header); migrated & deleted duplicate `localStorage.vocab_gemini_key`; sent API key once per request in `X-AI-API-Key` header only (removed duplicate `X-Gemini-API-Key` header and JSON body `api_key`).
   - **Tests:** `test_hardening_phase1.py` (header-only model/test-key/thesaurus tests).
10. **P1.10 — `api_submit_trap_answer` wrong regular distractor `quality = 2`**: **Đã sửa**
    - **Files:** `app/main.py`
    - **Details:** Changed regular wrong distractor from `quality = 3` to `quality = 2` (reversal trap remains `quality = 1`).
    - **Tests:** `test_hardening_phase1.py::TestTrapQuizWrongDistractorQuality`.
11. **P1.11 — `/api/translate` query token decoding & `is_tech_or_code`**: **Đã sửa**
    - **Files:** `app/main.py`
    - **Details:** Removed raw `request.url.query` `"a+"`/`"c+"` substring scan (which broke `?word=data+science`); matched exact `^(?:c\+\+|a\+|c#)$` on decoded value; removed `SELECT`/`INSERT`/`DELETE`/`UPDATE` from `is_tech_or_code`.
    - **Tests:** `test_hardening_phase1.py::TestTranslateQueryAndSqlHomonyms`.
12. **P1.12 — Canonical UK/US spelling normalization (Python & JS parity)**: **Đã sửa**
    - **Files:** `app/exam_quiz.py`, `app/static/app.js`
    - **Details:** Replaced `re.sub(r"or\b", "our", s)` / `.replace(/or\b/g, 'our')` with identical 166-entry UK->US token maps + `-ize/-ise` & `-yze/-yse` suffix normalization in `normalize_en_spelling` and `normalizeEnSpelling`.
    - **Tests:** `test_hardening_phase1.py::TestSpellingNormalizationAndParity` (`for!=four`, `or!=our`, `color==colour`, `realize==realise`, live Python<->Node parity across 166 dict entries & 40+ vectors), `test_exam_quiz.py::test_check_cloze_answer_accepts_uk_us_variants`.
13. **P1.13 — SSRF hardening (`app/ai_client.py`)**: **Đã sửa**
    - **Files:** `app/ai_client.py`, `test_ai_api_key.py` *(Rule 4 exception documented below)*
    - **Details:** Default-denied all `not ip.is_global` (unwrapping `ipv4_mapped`) unless `ALLOW_LOCAL_AI=1`, while always blocking link-local/cloud metadata (`169.254.0.0/16`, `fe80::/10`, `100.100.100.200`, multicast, unspecified); failed closed (`ValueError`) on `socket.gaierror`/`OSError`/empty DNS; disabled HTTP redirects across all requests & retry branches; enforced 2 MB streaming response cap; sanitized client-facing error messages.
    - **Rule 4 test updates in `test_ai_api_key.py`:** L218–229 mocked `socket.getaddrinfo -> 93.184.216.34` for offline `api.example.com` (previously relied on fail-open `socket.gaierror: pass`) and set `ALLOW_LOCAL_AI=1` for `localhost`/`127.0.0.1` opt-in assertions; L365/396–397 and L814–817 set `ALLOW_LOCAL_AI=1` strictly on explicit local-Ollama assertions.
    - **Tests:** `test_hardening_phase1.py::TestSSRFHardening`, `test_ai_api_key.py`.
14. **P1.14 — Fail-closed `_require_admin_key`, `Origin` CSRF check & `/api/thesaurus` query key rejection**: **Đã sửa**
    - **Files:** `app/main.py`, `conftest.py`
    - **Details:** `_require_admin_key` returns 403 unless `ADMIN_API_KEY` matches (`hmac.compare_digest`) or `DEV_NO_AUTH=1` (set in `conftest.py` for legacy test fixtures; unset via `monkeypatch` in fail-closed auth tests); `origin_csrf_middleware` returns 403 on `POST/PUT/PATCH/DELETE` when `Origin` is present and not in `CORS_ORIGINS`; `GET /api/thesaurus` returns 400 when query params include `gemini_api_key`, `api_key`, `x_ai_api_key`, or `ai_base_url`.
    - **Tests:** `test_hardening_phase1.py::TestAuthFailClosedAndOriginCSRF`, `test_hardening_phase1.py::TestThesaurusRejectsQuerySecrets`.
15. **P1.15 — `Content-Security-Policy-Report-Only` & conditional HSTS**: **Đã sửa**
    - **Files:** `app/main.py`
    - **Details:** Added `Content-Security-Policy-Report-Only` on responses and `Strict-Transport-Security: max-age=31536000; includeSubDomains` when request scheme or `X-Forwarded-Proto` is `https`.
    - **Tests:** `test_hardening_phase1.py::TestSecurityHeaders`.
16. **P1.16 — Tailwind v3.4.19 config/rebuild, v4 class cleanup, `?v=` bump & `.dockerignore`**: **Đã sửa**
    - **Files:** `tools/tailwind/tailwind.config.js`, `tools/tailwind/input.css`, `app/static/css/tailwind.min.css`, `app/static/index.html`, `app/static/app.js`, `.dockerignore`
    - **Details:** Replaced `shadow-xs`/`shadow-2xs` -> `shadow-sm` and `animate-in fade-in zoom-in` -> `transition-all`, rebuilt `tailwind.min.css` via one-off `npx tailwindcss@3.4.19 --minify` (59.8 KB, no `package.json`/`node_modules`), bumped `?v=20261221_p1`, added `tools/` to `.dockerignore`.
    - **Tests:** Browser UI check at 375px & 1440px (0 console errors, 0 horizontal overflow), `verifier` CSS class coverage audit.
- **Post-Review Hardening (`security-auditor` & `code-reviewer` fixes):**
  - `app/main.py`: `_get_allowed_origins` / `_resolve_cors_origins` automatically includes `RENDER_EXTERNAL_URL` and `http://localhost:{PORT}` / `http://127.0.0.1:{PORT}` when `CORS_ORIGINS` is unset; `_require_admin_key` strips whitespace on `ADMIN_API_KEY`.
  - `app/ai_client.py`: `resolve_effective_ai_config` blocks fallback to server env `CUSTOM_AI_API_KEY` when client overrides `base_url`; `call_ai_json` preserves `ValueError` message on malformed LLM JSON across self-heal and OpenAI-compat branches.
  - `app/static/app.js`: `handleGlobalKeydown` blocks all keys only inside text/form inputs and blocks only `Space`/`Enter` on buttons/`[role="button"]`/`[role="tab"]` (preserving `1`–`5`, arrow, and `A`–`D` shortcuts); `deleteWord` surfaces 401/403 admin-key toast; `applyBackgroundDOM` checks `safeBgUrl` for preset highlight.
- **Phase 1 Gate Summary:** `python3 -m pytest -q -p no:cacheprovider -m "not slow"` -> **436 passed, 0 failed**; `node --check app/static/app.js && node --check app/static/js/ui-motion.js` -> **PASS**; Browser 375px & 1440px -> **PASS (0 console errors, 0 overflow)**; `security-auditor` -> **PASS (0 blocking)**; `code-reviewer` -> **All Required items resolved**.


### Phase 2 — Learning Core (FSRS/SRS), NLP, Dictionary & Import

1. **P2.1 — FSRS-4.5/v5 forgetting curve, same-day short-term stability & damped difficulty (`app/srs.py`)**: **Đã sửa**
   - **Files:** `app/srs.py`
   - **Details:** Decoupled forgetting curve (`FSRS_DECAY = -0.5`, `FSRS_FACTOR = 19/81`) completely from `w[8]` (`w[8]` used solely in `exp(w[8])` inside recall stability); updated `next_interval` inverse formula so `R(S, S) = 0.9` and `next_interval(S, 0.9) ≈ S`; added 19-weight FSRS-5 short-term stability (`w[17]`, `w[18]`, with 17-weight padding compatibility) for same-day reviews (`elapsed_days < 1.0`); added linear damping `(10 - D) / 9` and mean reversion toward `D0(EASY)` in `next_difficulty`; cited FSRS-4.5/v5 specification in docstrings.
   - **Tests:** `test_hardening_phase2_srs.py` (41 tests).
2. **P2.2 — FSRS sole scheduler, timestamp `due_date` & SM-2 wrong-answer EF cap (`app/database.py`, `app/srs.py`)**: **Đã sửa**
   - **Files:** `app/database.py`, `app/srs.py`, `test_e2e_vocabmaster.py` *(Rule 4 updates documented below)*
   - **Details:** `update_srs_review` stores `fsrs_result.interval` and `fsrs_result.due_date` as sole scheduler while retaining SM-2 columns (`ease_factor`, `repetitions`, `status`); preserved exact timestamp `due_date = now + timedelta(days=interval)` without `00:00:00` UTC truncation; capped SM-2 `ease_factor` decrease on wrong answers (`quality < 3`) to at most `-0.2` (floor `1.3`).
   - **Rule 4 test updates in `test_e2e_vocabmaster.py`:** L607 (`test_t2_16_due_date_utc_midnight_normalization`, replaced `T00:00:00` truncation check with `now + interval` offset check), L1164 (`test_t4_05`, replaced hardcoded SM-2 `interval == 6` with `fsrs_interval`), L1198 (`test_t4_06`, replaced hardcoded SM-2 `interval == 1` with `fsrs_interval`).
   - **Tests:** `test_hardening_phase2_srs.py`, `test_e2e_vocabmaster.py`, `test_security_redteam.py::test_ast_audit_parameterization_compliance`.
3. **P2.3 — Offline full dictionary morphology, BOM, cycle limit, batched `IN (...)` & startup FTS check (`app/offline_full_dict.py`, `import_wiktionary_100k.py`)**: **Đã sửa**
   - **Files:** `app/offline_full_dict.py`, `import_wiktionary_100k.py`
   - **Details:** Restricted suffix POS heuristic strictly to `pos == "vocabulary"`; unified `-er/-est` handling between `lookup_full_dict` and `lookup_full_dict_bulk`; added `c[:-1]` for `-ves` words; prioritized `-ying -> -ie` before `-ing -> -e`; removed hyphen component split fallback; added `visited` set & max recursion depth `2` in `_clean_definition`; stripped `\ufeff` BOM from `row[0]`; batched candidate lookups into one parameterized `WHERE word COLLATE NOCASE IN (?, ...)` query; turned startup `ensure_fts_index` into a read-only row-count warning check and moved FTS rebuild to the end of `import_wiktionary_100k.py`.
   - **Tests:** `test_hardening_phase2_nlp.py`, `test_dict_208k_brutal.py`.
4. **P2.4 — `vocab_engine.py` exact POS matching, `normalize_pos`, duplicate dict keys AST guard, lexical fixes & article helper**: **Đã sửa**
   - **Files:** `app/vocab_engine.py`, `app/offline_full_dict.py`
   - **Details:** Replaced `"verb" in pos` and substring POS checks with exact normalized POS comparisons; updated `normalize_pos` to return `""` on empty/unrecognized input and map `phr.v` -> `"phrasal verb"` across all callers; removed all 19 duplicate static dict keys (`PRIMARY_POS_LOOKUP`: 5, `THESAURUS_CONTEXT_TRANSLATIONS`: 14) and added AST duplicate-key test; fixed `'slapdash'` (`'ẩu tả'`), `'verb'` POS (`"noun"`), and `'self-confidence'` example sentence; isolated `THESAURUS_CONTEXT_TRANSLATIONS` to thesaurus only; switched `get_clean_example_sentence` to whole-word `\b...\b` matching; added `indefinite_article` (`a`/`an`) helper.
   - **Tests:** `test_hardening_phase2_nlp.py` (incl. `ast.parse` duplicate-key test), `test_lexical_benchmark.py`, `test_edge_stress.py`.
5. **P2.5 — `exam_quiz.py` & JS `phr.v` cloze parity, pre-filter real questions, `ans_refs`, trap fallback, bucket dedupe & `used_word_modes`**: **Đã sửa**
   - **Files:** `app/exam_quiz.py`, `app/static/app.js`
   - **Details:** Skipped object placeholders (`sb`, `sth`, `something`, `someone`, `somebody`, `oneself`, `sb/sth`, `sth/sb`) in `phr.v` cloze across Python `pick_cloze_token` and JS `pickClozeToken`; applied filters before `build_real_exam_questions`; iterated all `ans_refs`; fell back to `trap_index = -1` when trap fails length ratio; deduplicated distractor buckets; keyed `used_word_modes` on `id or word`.
   - **Tests:** `test_hardening_phase2_import.py` (incl. Python<->Node `pickClozeToken` parity test), `test_exam_quiz.py`, `test_exam_api.py`.
6. **P2.6 — `vocab_import/` single normalization, `InlineAdapter`, `ExamCardAdapter`, Latin loanwords, 3-row table header & BOM**: **Đã sửa**
   - **Files:** `app/vocab_import/labels.py`, `app/vocab_import/schema.py`, `app/vocab_import/adapter_exam_card.py`, `app/vocab_import/adapter_inline.py`, `app/vocab_import/adapter_table.py`, `app/vocab_import/adapter_csv.py`
   - **Details:** Normalized entries once in `detect_and_parse`; prioritized `INLINE_RE` with explicit POS/IPA over `parse_labeled_line`; captured multi-word anchors in `ROLE_RE`/`ROLE_VI_RE`, reset section on `DECK_RE`, and preserved 3-digit `50x` deck codes in `also_in`; allowed Latin loanwords (`café`, `naïve`, `résumé`, `façade`) while blocking Vietnamese diacritics; searched first 3 table rows for header; stripped `\ufeff` BOM in `match_label_key`.
   - **Tests:** `test_hardening_phase2_import.py`, `test_exam_parser.py`, `test_import_adapters.py`.
7. **P2.7 — `parsers.py` CSV empty header cells/token match, PDF table dedupe, ReDoS/IPA regex & single-pass streamed DOCX**: **Đã sửa**
   - **Files:** `app/parsers.py`, `app/main.py`
   - **Details:** Preserved empty CSV header cells and matched headers by exact token; excluded PyMuPDF table bounding boxes from page text extraction; replaced backtracking chapter-heading regex with linear non-ReDoS regex and stripped `/.../` only when IPA symbols are present; enforced DOCX zip-bomb cap on actual streamed decompressed bytes and parsed DOCX once in `upload_document`.
   - **Tests:** `test_hardening_phase2_import.py` (19 tests incl. <50ms ReDoS timing, spoofed-header zip bomb, PDF table dedupe, single-open DOCX).
- **Phase 2 Gate Summary:** `python3 -m pytest -q -p no:cacheprovider -m "not slow"` -> **514 passed, 0 failed (62.84s)**; `node --check app/static/app.js && node --check app/static/js/ui-motion.js` -> **PASS**; `code-reviewer` -> **APPROVE (0 Critical, 0 Required)**.

### Phase 3 — Performance, Mobile/A11y UI & Render Deployment

1. **P3.1 — Translation resilience, bounded LRU cache, regex precompilation, `max_words` pre-slicing & shared thread pool (`app/vocab_engine.py`, `app/offline_full_dict.py`)**: **Đã sửa**
   - **Files:** `app/vocab_engine.py`, `app/offline_full_dict.py`
   - **Details:** Added thread-safe per-provider circuit breaker (`gtx`, `mymemory`, `datamuse`; threshold=3, cooldown=60s); removed duplicate Tier 4 lookup; guarded `translate_single_word_robust` and document extractors against sending full sentences to single-word endpoints; converted `_TRANSLATION_CACHE` to a locked `OrderedDict` LRU (`maxsize=4096`) skipping error fallbacks, capped `not_found`/network-error cache TTL at 60s, and returned `deepcopy` from cache getters; hoisted hot-path regexes (`_GLUED_VN_RE`, structured/TF-IDF patterns) to module level; applied `max_words` before batch translation in `extract_with_builtin_engine`; lifted the hardcoded 100-word cap in `process_document_vocabulary`; replaced per-call `ThreadPoolExecutor` creation with a shared module-level pool (`max_workers=8`) and reduced SQLite `PRAGMA cache_size` in `offline_full_dict.py` from `-64000` to `-8000`.
   - **Tests:** `test_hardening_phase3.py`, `test_edge_stress.py`, `test_lexical_benchmark.py`.
2. **P3.2 — Async routes, `run_in_threadpool`, bounded `enrich-thesaurus`, SQLite pragmas/indexes/`json_valid`, 25 MB `_TTS_CACHE` & `/api/words` payload dedupe (`app/main.py`, `app/database.py`)**: **Đã sửa**
   - **Files:** `app/main.py`, `app/database.py`
   - **Details:** Converted `/api/health` to `async def`; wrapped sync I/O in `api_search_topics` (`check_words_saved_status`), `api_upload_background`, and startup `ensure_fts_index` with `run_in_threadpool`; bounded `POST /api/words/enrich-thesaurus` with max concurrency `5` (`asyncio.Semaphore(5)`) and a 20s time budget; set `PRAGMA synchronous = NORMAL` & `PRAGMA temp_store = MEMORY` in `get_connection()`; added `json_valid(...) = 1` before all `json_each` queries; created indexes `idx_review_logs_mode` and `idx_words_cross_exam_count`; replaced `_TTS_CACHE` with atomic `ByteBoundedLRUCache(max_bytes=25 MB)` skipping partial multi-chunk streams; removed unused duplicate `"items"` key from `GET /api/words`.
   - **Tests:** `test_hardening_phase3.py`, `test_exam_api.py`, `test_security_redteam.py::test_ast_audit_parameterization_compliance`.
3. **P3.3 — Rate-limit middleware inside CORS, `OPTIONS` bypass, strict 25 req/min tier & bounded key store (`app/main.py`)**: **Đã sửa**
   - **Files:** `app/main.py`
   - **Details:** Registered `CORSMiddleware` outside `rate_limit_middleware` so 429/403 responses carry CORS headers; bypassed `OPTIONS` preflight; enforced strict `25 req/min` tier on `/api/test-ai-key`, `/api/test-gemini-key`, `/api/ai/models`, `/api/words/enrich-thesaurus`, `/api/translate-smart`, `/api/upload`, `/api/upload-background`; bounded `_RATE_LIMIT_STORE` to `4096` keys with expired-key pruning and LRU eviction.
   - **Tests:** `test_hardening_phase3.py`.
4. **P3.4 — Frontend `defer` Lucide, `refreshIcons`, `AbortController` + request IDs, unified TTS manager, Fisher-Yates, batch save & lazy Unsplash (`app/static/index.html`, `app/static/app.js`)**: **Đã sửa**
   - **Files:** `app/static/index.html`, `app/static/app.js`
   - **Details:** Added `defer` to `lucide.min.js` and replaced all 13 direct `lucide.createIcons()` calls with container-scoped `refreshIcons(container)`; added `AbortController` + request ID guards to `loadWords`, `startTrapQuizSession`, `executeTopicSearch`, `lookupWord`, `executeSmartTranslation` and aborted in-flight requests on `switchTab`; unified all TTS playback in `ttsManager` preventing overlapping audio; cleared `#premade-modal` close timer on reopen; replaced biased `.sort()` shuffles with `fisherYatesShuffle`; switched Translator bulk save to `POST /api/words/batch`; lazy-loaded Settings Unsplash preset thumbnails via `data-src` on modal open.
   - **Tests:** `node --check app/static/app.js`, browser verification (375px & 1440px).
5. **P3.5 — CSS/GPU `will-change`, transform `uivDotBounce`, `uiv-lite-gpu` loader/blur fixes, `@keyframes` dedupe & `uiverse-bundle.min.css` rebuild (`app/static/style.css`, `app/static/css/uiverse-*.css`, `tools/build_uiverse_bundle.py`)**: **Đã sửa**
   - **Files:** `app/static/style.css`, `app/static/css/uiverse-*.css`, `app/static/css/uiverse-bundle.min.css`, `tools/build_uiverse_bundle.py`
   - **Details:** Scoped `will-change` strictly to hover/focus/active states; rewrote `uivDotBounce` to `transform`-only; updated `html.uiv-lite-gpu` to keep `.animate-spin` and loaders animated while disabling heavy `filter: blur(...)`; removed 9 duplicate `@keyframes` definitions from source files keeping canonical `uiverse-animations.css` definitions; rebuilt `uiverse-bundle.min.css` (34 unique `@keyframes`, 0 duplicates).
   - **Tests:** Automated CSS/AST audit, browser verification (375px & 1440px).
6. **P3.6 — Mobile `<1024px` horizontal tab bar, WCAG AA theme tokens, 5-modal focus trap + `inert`, `#toast` `inert`, `<label for>` & `aria-label` fixes (`app/static/index.html`, `app/static/style.css`, `app/static/css/uiverse-*.css`, `app/static/app.js`, `app/static/js/ui-motion.js`)**: **Đã sửa**
   - **Files:** `app/static/index.html`, `app/static/style.css`, `app/static/css/uiverse-tokens-bg.css`, `app/static/css/uiverse-buttons-toggles.css`, `app/static/css/uiverse-inputs-nav.css`, `app/static/css/uiverse-tables-modals.css`, `app/static/css/uiverse-bundle.min.css`, `app/static/css/tailwind.min.css`, `app/static/app.js`, `app/static/js/ui-motion.js`
   - **Details:** Replaced `<1024px` vertical 10-tab stack with a horizontal scrollable pill tab strip and scoped `lg:max-h-[calc(100vh-6rem)] lg:overflow-y-auto` to desktop; added WCAG AA `--primary-text` and `--primary-btn-bg` tokens (`#b45309` Amber 5.02:1, `#047857` Emerald 5.48:1, `#0369a1` Ocean 5.93:1); added Tab/Shift+Tab focus trap, focus restoration, and background `inert` for all 5 modals; added `inert` on hidden `#toast`; associated all form `<label for>` controls and converted non-control `<label>` headings to `<span>`; removed hardcoded `0` from tab `aria-label`s; rebuilt `tailwind.min.css` & `uiverse-bundle.min.css` and bumped `?v=20261222_p3`.
   - **Tests:** Browser verification at 375px & 1440px, automated WCAG/DOM checks.
7. **P3.7 — Render & Docker deployment hardening (`Dockerfile`, `requirements.txt`, `requirements-dev.txt`, `render.yaml`, `docker-compose.yml`, `README.md`, `app/main.py`)**: **Đã sửa**
   - **Files:** `Dockerfile`, `requirements.txt`, `requirements-dev.txt`, `render.yaml`, `docker-compose.yml`, `README.md`, `.dockerignore`, `app/main.py`
   - **Details:** Non-root `appuser` (`uid 10001`) owning `/app/data` and `exec python -m uvicorn ... --proxy-headers --forwarded-allow-ips='*'` in `Dockerfile`; pinned exact `==` versions from `pip freeze` in `requirements.txt` and split `pytest` + `httpx` into `requirements-dev.txt`; kept `plan: free` per user decision in `render.yaml` with `ADMIN_API_KEY` (`sync: false`), placeholder `CORS_ORIGINS` (`https://<service>.onrender.com`), and no `ALLOW_LOCAL_AI`; logged startup warning in `app/main.py` when `VOCAB_DATA_DIR` is not on a persistent disk; bound `127.0.0.1:8000:8000` with `mem_limit: 512m` and `no-new-privileges:true` in `docker-compose.yml`; updated `README.md` with new env vars, Render guide, and `PyMuPDF` GNU AGPL-3.0 license notice.
   - **Tests:** `test_hardening_phase3.py` (ephemeral `VOCAB_DATA_DIR` warning), static config validation.
8. **P3.8 — `docker build` & healthcheck verification**: **Bỏ qua (máy không có Docker)**
   - **Details:** `which docker && docker info` returned `docker: command not found` (neither `docker` nor `podman` installed on host). Skipped per prompt Section 6.8 rule.
- **Post-Review Hardening (`security-auditor` & `code-reviewer` fixes):**
  - `tools/build_uiverse_bundle.py` & `app/static/css/uiverse-bundle.min.css`: fixed media-query `and(`/`or(`/`not(` spacing regexes with `(?<![:\w-])` lookbehind so CSS `:not(...)` pseudo-classes never gain a space before `(`, added `:[a-z-]+\s+\(` post-minify guard, and rebuilt `uiverse-bundle.min.css` (`0` broken pseudo-classes, `34` unique `@keyframes`).
  - `app/static/app.js`: removed `abortAsyncFlow('loadWords')` from `switchTab()` so tab navigation never cancels global `state.words` initialization or deck-filter loads.
  - `app/vocab_engine.py`: extracted `_ensure_translation_cache_warmed()` and updated `get_translation_cache()` to return a locked shallow `dict` copy.
  - `app/main.py` & `conftest.py`: normalized trailing slashes in `_classify_rate_limit()`, filtered unedited `https://<service>.onrender.com` placeholder in `_resolve_cors_origins()` with `RENDER_EXTERNAL_URL` fallback, and added `reset_provider_circuits()` between pytest modules.
  - `Dockerfile` & `.dockerignore`: ensured `dict_av.db` uses `journal_mode=DELETE` with read-only `/app` (`chown -R appuser:appuser /app/data` only) and excluded `app/static/uploads/*` in `.dockerignore`.
- **Phase 3 Gate Summary:** `python3 -m pytest -q -p no:cacheprovider -m "not slow"` -> **534 passed, 0 failed (130.81s)**; `node --check app/static/app.js && node --check app/static/js/ui-motion.js` -> **PASS**; Browser 375px & 1440px -> **PASS (0 console errors, 0 overflow, mobile horizontal tab bar 333x62.375px, 5-modal & `#toast` `inert` verified)**; `security-auditor` -> **PASS (0 blocking)**; `code-reviewer` -> **All Critical/Required items resolved**; `docker build` -> **Skipped (`docker: command not found`)**.
