---
type: community
cohesion: 0.08
members: 46
---

# Core Module Architecture

**Cohesion:** 0.08 - loosely connected
**Members:** 46 nodes

## Members
- [[108K Offline Dictionary (appoffline_full_dict.py)]] - code - app/offline_full_dict.py
- [[130-Case 4-Tier Opaque-Box E2E Suite]] - code - test_e2e_vocabmaster.py
- [[9-Tab SPA Shell (index.html)]] - code - app/static/index.html
- [[BENCHMARK_SPEC (55 Polysemous Words)]] - code - test_lexical_benchmark.py
- [[BUILTIN_VOCAB_DB]] - code - app/vocab_engine.py
- [[Core Smoke Verification Suite (test_app.py)]] - code - test_app.py
- [[Curated Thesaurus & Polysemy Guard Maps]] - code - app/vocab_engine.py
- [[Docker Compose Service & Persistent Volume Config]] - code - docker-compose.yml
- [[Document Parsers (appparsers.py)]] - code - app/parsers.py
- [[Edge, Parser Stress & Blackout Resilience Suite]] - code - test_edge_stress.py
- [[FakeHTTPSession & FakeHTTPResponse Mocks]] - code - test_ai_api_key.py
- [[FastAPI Application (appmain.py)]] - code - app/main.py
- [[Frontend SPA Controller (appstaticapp.js)]] - code - app/static/app.js
- [[Initial Vocabulary Seeder (SAMPLE_WORDS)]] - code - seed_data.py
- [[Inline Theme & Font Bootstrapper]] - code - app/static/index.html
- [[Multi-Provider AI Client (appai_client.py)]] - code - app/ai_client.py
- [[Multi-Provider AI Key & Routing Test Suite]] - code - test_ai_api_key.py
- [[One-Click Uvicorn Launcher (run.sh)]] - code - run.sh
- [[Python Package Requirements]] - code - requirements.txt
- [[QA Translation & Extraction Suite (test_vocabmaster_pro.py)]] - code - test_vocabmaster_pro.py
- [[R4 5-Dimension Lexical Benchmark Suite]] - code - test_lexical_benchmark.py
- [[Red-Team XSS, SQLi & Key Hygiene Audit Suite]] - code - test_security_redteam.py
- [[Render Docker Blueprint]] - code - render.yaml
- [[SQLite Database Layer (appdatabase.py)]] - code - app/database.py
- [[Spaced Repetition Engine (appsrs.py)]] - code - app/srs.py
- [[Supplemental Offline Dictionary JSON]] - code - app/offline_dict.json
- [[Theme, Dark Mode, 3D Flashcard & CEFR Stylesheet]] - code - app/static/style.css
- [[UI Motion Runtime (appstaticjsui-motion.js)]] - code - app/static/js/ui-motion.js
- [[VocabMaster Pro Documentation (README.md)]] - document - README.md
- [[_THESAURUS_CACHE (LRU TTL Cache)]] - code - app/vocab_engine.py
- [[batch_translate_gtx]] - code - app/vocab_engine.py
- [[clean_vietnamese_text]] - code - app/vocab_engine.py
- [[extract_prose_vocab_entries (Prose & Idiom Extractor)]] - code - app/vocab_engine.py
- [[extract_structured_vocab_entries (Table & List Extractor)]] - code - app/vocab_engine.py
- [[extract_with_ai (Multi-Provider AI Extractor)]] - code - app/vocab_engine.py
- [[extract_with_builtin_engine (Dual-Strategy Offline NLP)]] - code - app/vocab_engine.py
- [[fetch_thesaurus (Smart Polysemy-Guarded Thesaurus)]] - code - app/vocab_engine.py
- [[filter_by_semantic_tfidf (TF-IDF Cosine Filter)]] - code - app/vocab_engine.py
- [[generate_smart_distractors]] - code - app/vocab_engine.py
- [[get_http_session (Pooled HTTP Session)]] - code - app/vocab_engine.py
- [[get_translation_cache]] - code - app/vocab_engine.py
- [[process_document_vocabulary (Hybrid Extractor)]] - code - app/vocab_engine.py
- [[test_ast_audit_parameterization_compliance]] - code - test_security_redteam.py
- [[translate_chunk_gtx (Multi-Tier Translation)]] - code - app/vocab_engine.py
- [[translate_single_word_robust]] - code - app/vocab_engine.py
- [[translate_smart_with_ai]] - code - app/vocab_engine.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Core_Module_Architecture
SORT file.name ASC
```
