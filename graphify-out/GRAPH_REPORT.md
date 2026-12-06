# Graph Report - VocabMaster_Pro  (2026-12-06)

## Corpus Check
- 32 files · ~172,088 words
- Verdict: corpus is large enough that graph structure adds value.
- Unclassified: 4 file(s) not represented in the graph (top: (none) 2, .db 1, .bat 1)

## Summary
- 1235 nodes · 2540 edges · 65 communities (42 shown, 23 thin omitted)
- Extraction: 98% EXTRACTED · 2% INFERRED · 0% AMBIGUOUS · INFERRED: 55 edges (avg confidence: 0.79)
- Token cost: 0 input · 0 output

## Community Hubs (Navigation)
- Smart Translation & Context NLP
- Document Upload & Parsers
- Theme, Font & Background UI
- Multi-Provider AI Gateway
- SM-2 Algorithm & Tests
- Core Module Architecture
- Translation API Verification
- AI HTTP Test Mocks
- FastAPI REST Endpoints
- E2E Study Lifecycle Tests
- Lexical Benchmark Runner
- Vocab Table & SRS UI
- UI Motion Runtime
- SQLite Database CRUD
- Cloze & Feature E2E Tests
- 108K Offline Dictionary & GTX
- Compound & Unicode Lookup Tests
- AI Provider Error & Discovery
- FSRS v5 Cognitive Engine
- Modals & Clipboard Controls
- DOCX & PDF Stress Tests
- Gemini JSON Parser Tests
- Client AI Header & Keys
- SQL Injection Security Tests
- Offline Fallback Resilience Tests
- XSS & Sanitization Security Tests
- Pydantic API Payloads
- SRS Utilities & Leech Detection
- Chunked AI Vocab Extraction
- Secret Hygiene & Traversal Tests
- Bulk Delete & DB Clearing
- DB Init, Stats & Seeder
- Real-World E2E User Journeys
- Provider & Model Normalization
- Smart Distractor Generator
- SRS Boundary Stress Tests
- API Key & SSRF Validation
- Thesaurus Lookup & Quick-Save
- Docker Compose Deployment
- Render Cloud Blueprint
- Study Review Stats Sync
- Thread-Safe LRU Cache
- Thesaurus & Translator Rendering
- UIverse CSS Design System
- Due Queue & Theme Sync
- Admin-Key Protected Bulk Actions
- E2E Isolated Test Fixture
- TTS Audio & Toast Feedback
- Input Sanitization & Translate
- File Drop-Zone Upload UI
- Google TTS Proxy & Root
- Tab Navigation & Glider
- Definition-Level POS Matching
- Local Uvicorn Launch Script
- Document Deletion Flow
- Single Word Deletion Flow
- Document Listing Flow
- Reader Document Detail Flow
- Custom Background Upload
- SRS Mode Segmented Tabs
- Ease-Hell Prevention Guard
- Background Deletion Endpoint
- Word Context Mapping
- Stagger Animation Observers
- Stat Counter Observers

## God Nodes (most connected - your core abstractions)
1. `TestTier1FeatureCoverage` - 59 edges
2. `TestTier2BoundaryCornerCases` - 59 edges
3. `calculate_sm2()` - 38 edges
4. `showToast()` - 36 edges
5. `fetch_thesaurus()` - 32 edges
6. `get_db_context()` - 23 edges
7. `generate_smart_distractors()` - 23 edges
8. `lookup_full_dict()` - 22 edges
9. `extract_text_from_docx()` - 21 edges
10. `call_ai_json()` - 20 edges

## Surprising Connections (you probably didn't know these)
- `Python Package Requirements` --conceptually_related_to--> `filter_by_semantic_tfidf (TF-IDF Cosine Filter)`  [INFERRED]
  requirements.txt → app/vocab_engine.py
- `Python Package Requirements` --conceptually_related_to--> `FastAPI Application (app/main.py)`  [INFERRED]
  requirements.txt → app/main.py
- `Python Package Requirements` --conceptually_related_to--> `Document Parsers (app/parsers.py)`  [INFERRED]
  requirements.txt → app/parsers.py
- `TestStudyModesAndSRSStress` --uses--> `LRUCache`  [INFERRED]
  test_edge_stress.py → app/main.py
- `test_thesaurus_engine()` --calls--> `fetch_thesaurus()`  [EXTRACTED]
  test_app.py → app/vocab_engine.py

## Import Cycles
- None detected.

## Communities (65 total, 23 thin omitted)

### Community 0 - "Smart Translation & Context NLP"
Cohesion: 0.06
Nodes (28): api_translate_smart(), build_word_context_map(), find_context_sentence(), batch_translate_gtx(), _build_reverse_thesaurus_indices(), clean_vietnamese_text(), extract_prose_vocab_entries(), extract_structured_vocab_entries() (+20 more)

### Community 1 - "Document Upload & Parsers"
Cohesion: 0.07
Nodes (16): save_document(), upload_document(), _sync_process_upload(), clean_text(), extract_text_from_csv(), extract_text_from_docx(), extract_text_from_pdf(), extract_text_from_txt() (+8 more)

### Community 2 - "Theme, Font & Background UI"
Cohesion: 0.06
Nodes (53): APP_FONTS, applyBackgroundDOM(), applyFont(), applyFontScale(), applyThemeColor(), applyThemeMode(), BG_PRESETS, checkFillAnswer() (+45 more)

### Community 3 - "Multi-Provider AI Gateway"
Cohesion: 0.05
Nodes (57): AI_PROVIDERS Registry, call_ai_json, extract_gemini_text, get_providers_metadata, list_provider_models, parse_json_from_llm, redact_secret, resolve_effective_ai_config (+49 more)

### Community 4 - "SM-2 Algorithm & Tests"
Cohesion: 0.05
Nodes (3): calculate_sm2(), test_srs_algorithm(), TestTier2BoundaryCornerCases

### Community 5 - "Core Module Architecture"
Cohesion: 0.08
Nodes (46): Multi-Provider AI Client (app/ai_client.py), SQLite Database Layer (app/database.py), FastAPI Application (app/main.py), Supplemental Offline Dictionary JSON, 108K Offline Dictionary (app/offline_full_dict.py), Document Parsers (app/parsers.py), Spaced Repetition Engine (app/srs.py), Frontend SPA Controller (app/static/app.js) (+38 more)

### Community 6 - "Translation API Verification"
Cohesion: 0.06
Nodes (9): call_translate_api(), has_vietnamese_characters(), TestFileUploadAndBulkExtraction, TestInflectionsAndLemmatization, TestNoUntranslatedFallbackRule, TestPhrasesAndCollocations, TestSingleWordTranslation, TestSmartContextualTranslation (+1 more)

### Community 7 - "AI HTTP Test Mocks"
Cohesion: 0.09
Nodes (19): FakeHTTPResponse, FakeHTTPSession, TestLiveModelDiscoveryAndSelfHealing, handler(), handler(), handler(), TestProvidersAndKeyTestingEndpoints, handler() (+11 more)

### Community 8 - "FastAPI REST Endpoints"
Cohesion: 0.07
Nodes (16): get_providers_metadata(), api_delete_background(), api_get_ai_providers(), api_get_document_detail(), api_get_documents(), api_get_due_words(), api_get_stats(), api_health() (+8 more)

### Community 10 - "Lexical Benchmark Runner"
Cohesion: 0.08
Nodes (8): evaluate_all(), evaluate_word(), get_thesaurus_cached(), is_candidate_pos_invalid(), main(), print_banner(), run_standalone_benchmark(), TestLexicalBenchmarkSuite

### Community 11 - "Vocab Table & SRS UI"
Cohesion: 0.10
Nodes (35): changeVocabPage(), changeVocabPageSize(), checkSrsTyping(), clearAllWords(), clearMatchTimeouts(), debounceFilterVocabTable(), decodeHtmlEntities(), deleteWord() (+27 more)

### Community 12 - "UI Motion Runtime"
Cohesion: 0.12
Nodes (35): animatePaneEntrance(), animateStatElement(), step(), applyStaggerToContainer(), bindCelebrateObservers(), bindGlobalListeners(), bindSegmentedTabSelects(), bindSidebarAndThemeObservers() (+27 more)

### Community 13 - "SQLite Database CRUD"
Cohesion: 0.12
Nodes (15): check_words_saved_status(), _compute_elapsed_days(), count_words(), delete_word_by_id(), get_all_documents(), get_all_words(), get_db_context(), get_document_by_id() (+7 more)

### Community 15 - "108K Offline Dictionary & GTX"
Cohesion: 0.14
Nodes (11): translate_text_gtx_single(), _cached_lookup(), _clean_definition(), clean_vietnamese_meaning(), _extract_pos_meaning_from_html(), generate_lemmatized_candidates(), get_db_connection(), lookup_full_dict() (+3 more)

### Community 17 - "AI Provider Error & Discovery"
Cohesion: 0.16
Nodes (10): call_ai_json(), _extract_google_error_info(), _gemini_model_sort_key(), _get_default_session(), _is_gemini_auth_error(), list_provider_models(), _map_openai_compat_error(), redact_secret() (+2 more)

### Community 18 - "FSRS v5 Cognitive Engine"
Cohesion: 0.14
Nodes (8): FSRSEngine, FSRSRating, update_srs_review, calculate_fuzz, calculate_sm2, detect_leech, estimate_retrievability, prevent_ease_hell

### Community 19 - "Modals & Clipboard Controls"
Cohesion: 0.16
Nodes (24): clearAllDocuments(), closeAddWordModal(), closeAllModals(), closePremadeModal(), closeSettingsModal(), closeUploadModal(), copyTranslatorOutput(), fallbackCopy() (+16 more)

### Community 21 - "Gemini JSON Parser Tests"
Cohesion: 0.13
Nodes (8): extract_gemini_text(), parse_json_from_llm(), clean_ai_env(), clear_caches(), client(), isolated_db(), patch_http_session(), TestGeminiThinkingAndJsonParsing

### Community 22 - "Client AI Header & Keys"
Cohesion: 0.24
Nodes (21): buildAiHeaders(), getActiveAiKey(), getMergedProviderModels(), getPendingAiFormValues(), isAiConfigured(), isValidHeaderAscii(), loadStoredAiKeys(), normalizeAiProvider() (+13 more)

### Community 26 - "Pydantic API Payloads"
Cohesion: 0.17
Nodes (12): AIKeyTestPayload, AIModelsListPayload, api_add_manual_word(), api_add_word(), api_list_ai_models(), api_review_word(), GeminiKeyPayload, ManualWordPayload (+4 more)

### Community 27 - "SRS Utilities & Leech Detection"
Cohesion: 0.15
Nodes (6): calculate_fuzz(), CardState, detect_leech(), estimate_retrievability(), FSRSReviewOutput, SM2Quality

### Community 28 - "Chunked AI Vocab Extraction"
Cohesion: 0.15
Nodes (9): _build_vocab_extraction_prompt(), _coerce_vocab_items_list(), _run_chunk(), _fetch_dm(), get_http_session(), _is_auth_error_msg(), process_single_gemini_chunk(), translate_chunk_gtx() (+1 more)

### Community 30 - "Bulk Delete & DB Clearing"
Cohesion: 0.16
Nodes (8): clear_all_documents_db(), clear_all_words_db(), delete_document_by_id(), api_clear_all_documents(), api_clear_all_words(), api_delete_document(), api_delete_word(), _require_admin_key()

### Community 31 - "DB Init, Stats & Seeder"
Cohesion: 0.15
Nodes (6): get_connection(), get_stats(), init_db(), test_database_crud(), client(), setup_test_env()

### Community 33 - "Provider & Model Normalization"
Cohesion: 0.19
Nodes (6): normalize_model(), normalize_provider(), resolve_gemini_fallback_models(), _extract_ai_request_config(), _normalize_gemini_model(), _resolve_gemini_models()

### Community 36 - "API Key & SSRF Validation"
Cohesion: 0.22
Nodes (3): sanitize_api_key(), validate_base_url(), TestKeySanitizationAndSSRF

### Community 37 - "Thesaurus Lookup & Quick-Save"
Cohesion: 0.24
Nodes (11): clearThesaurusInput(), encodeJsArg(), executeThesaurusSearch(), initThesaurus(), normalizeLookupWord(), openThesaurusFromReader(), quickThesaurusLookup(), saveQuickThesaurusWord() (+3 more)

### Community 38 - "Docker Compose Deployment"
Cohesion: 0.18
Nodes (10): services, vocabmaster, build, container_name, environment, ports, restart, volumes (+2 more)

### Community 39 - "Render Cloud Blueprint"
Cohesion: 0.18
Nodes (10): key, value, services, autoDeploy, envVars, healthCheckPath, name, plan (+2 more)

### Community 40 - "Study Review Stats Sync"
Cohesion: 0.22
Nodes (10): checkFillAnswer, handleMatchCardClick, loadStats, rateCard, selectQuizAnswer, submitSrsReview, get_stats, GET /api/stats (+2 more)

### Community 42 - "Thesaurus & Translator Rendering"
Cohesion: 0.31
Nodes (10): cleanVietnamese(), executeSmartTranslation(), extractVocabFallbackFromText(), renderThesaurusInitialFast(), renderThesaurusList(), renderThesaurusResult(), renderTranslatorVocabGrid(), setBadgeLabel() (+2 more)

### Community 43 - "UIverse CSS Design System"
Cohesion: 0.22
Nodes (9): Frontend Application State, handlePointerDown (Ripple), handlePointerMove (Spotlight), UIverse Motion & Animation Choreography, UIverse Buttons, Toggles & Rating Controls, UIverse Card Surfaces & 3D Flashcards, UIverse Tables, Reader & Modal Surfaces, UIverse Grid & Aurora Background (+1 more)

### Community 44 - "Due Queue & Theme Sync"
Cohesion: 0.25
Nodes (8): filterVocabTable, initSrsSession, setThemeMode, get_due_words, GET /api/words/due, window.VocabUI Controller, bindThemeToggle, setVocabFilterTab

### Community 45 - "Admin-Key Protected Bulk Actions"
Cohesion: 0.29
Nodes (7): clearAllDocuments, clearAllWords, clear_all_documents_db, clear_all_words_db, DELETE /api/documents, DELETE /api/words, _require_admin_key

### Community 47 - "TTS Audio & Toast Feedback"
Cohesion: 0.33
Nodes (6): showToast, speakText, GET /api/tts, showToastEffect, triggerAudioWave, UIverse Loaders, Tooltips & Wave Toasts

### Community 49 - "File Drop-Zone Upload UI"
Cohesion: 0.40
Nodes (5): formatFileSize(), handleFileSelect(), initUploadDropZone(), openUploadModal(), setSelectedUploadFile()

### Community 51 - "Tab Navigation & Glider"
Cohesion: 0.50
Nodes (4): switchTab, animatePaneEntrance, updateSidebarGlider, UIverse Inputs, Search Glow & Glider Nav

### Community 53 - "Local Uvicorn Launch Script"
Cohesion: 0.50
Nodes (3): PATH, PYTHONPATH, run.sh script

### Community 54 - "Document Deletion Flow"
Cohesion: 0.67
Nodes (3): deleteCurrentDocument, delete_document_by_id, DELETE /api/documents/{doc_id}

### Community 55 - "Single Word Deletion Flow"
Cohesion: 0.67
Nodes (3): deleteWord, delete_word_by_id, DELETE /api/words/{word_id}

### Community 56 - "Document Listing Flow"
Cohesion: 0.67
Nodes (3): loadDocuments, get_all_documents, GET /api/documents

### Community 57 - "Reader Document Detail Flow"
Cohesion: 0.67
Nodes (3): loadReaderDoc, get_document_by_id, GET /api/documents/{doc_id}

## Knowledge Gaps
- **55 isolated node(s):** `PATH`, `PYTHONPATH`, `extract_gemini_text`, `parse_json_from_llm`, `prevent_ease_hell` (+50 more)
  These have ≤1 connection - possible missing edges or undocumented components. (Counts symbols only; 442 node(s) total have ≤1 connection when file, concept and rationale nodes are included.)
- **23 thin communities (<3 nodes) omitted from report** — run `graphify query` to explore isolated nodes.

## Suggested Questions
_Questions this graph is uniquely positioned to answer:_

- **Why does `LRUCache` connect `Thread-Safe LRU Cache` to `Document Upload & Parsers`, `Multi-Provider AI Gateway`, `SRS Boundary Stress Tests`, `FastAPI REST Endpoints`, `TTS Audio & Toast Feedback`?**
  _High betweenness centrality (0.235) - this node is a cross-community bridge._
- **What connects `PATH`, `PYTHONPATH`, `extract_gemini_text` to the rest of the system?**
  _55 weakly-connected nodes found - possible documentation gaps or missing edges._
- **Should `Smart Translation & Context NLP` be split into smaller, more focused modules?**
  _Cohesion score 0.05780885780885781 - nodes in this community are weakly interconnected._
- **Why does `GET /api/translate` connect `Multi-Provider AI Gateway` to `Thread-Safe LRU Cache`?**
  _High betweenness centrality (0.214) - this node is a cross-community bridge._
- **Should `Document Upload & Parsers` be split into smaller, more focused modules?**
  _Cohesion score 0.07377049180327869 - nodes in this community are weakly interconnected._
- **Should `Theme, Font & Background UI` be split into smaller, more focused modules?**
  _Cohesion score 0.0576271186440678 - nodes in this community are weakly interconnected._
- **Should `Multi-Provider AI Gateway` be split into smaller, more focused modules?**
  _Cohesion score 0.05388471177944862 - nodes in this community are weakly interconnected._