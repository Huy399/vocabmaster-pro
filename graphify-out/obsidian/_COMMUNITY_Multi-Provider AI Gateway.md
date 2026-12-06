---
type: community
cohesion: 0.05
members: 57
---

# Multi-Provider AI Gateway

**Cohesion:** 0.05 - loosely connected
**Members:** 57 nodes

## Members
- [[AI_PROVIDERS Registry]] - code - app/ai_client.py
- [[AI_PROVIDERS_CONFIG]] - code - app/static/app.js
- [[GET apiaiproviders]] - code - app/main.py
- [[GET apithesaurus]] - code - app/main.py
- [[GET apitranslate]] - code - app/main.py
- [[GET apiwords]] - code - app/main.py
- [[IDIOMS_MAP]] - code - app/main.py
- [[Offline Vocabulary Dictionary (JSON)]] - document - app/offline_dict.json
- [[POST apiaimodels]] - code - app/main.py
- [[POST apitest-ai-key]] - code - app/main.py
- [[POST apitranslate-smart]] - code - app/main.py
- [[POST apiupload]] - code - app/main.py
- [[POST apiwordsmanual]] - code - app/main.py
- [[_extract_ai_request_config]] - code - app/main.py
- [[buildAiHeaders]] - code - app/static/app.js
- [[call_ai_json]] - code - app/ai_client.py
- [[check_words_saved_status]] - code - app/database.py
- [[clean_text]] - code - app/parsers.py
- [[clean_vietnamese_meaning]] - code - app/offline_full_dict.py
- [[count_words]] - code - app/database.py
- [[executeSmartTranslation]] - code - app/static/app.js
- [[extract_gemini_text]] - code - app/ai_client.py
- [[extract_text_from_csv]] - code - app/parsers.py
- [[extract_text_from_docx]] - code - app/parsers.py
- [[extract_text_from_pdf]] - code - app/parsers.py
- [[extract_text_from_txt]] - code - app/parsers.py
- [[generate_lemmatized_candidates]] - code - app/offline_full_dict.py
- [[get_all_words]] - code - app/database.py
- [[get_db_connection (dict_av.db)]] - code - app/offline_full_dict.py
- [[get_db_context]] - code - app/database.py
- [[get_providers_metadata]] - code - app/ai_client.py
- [[init_db]] - code - app/database.py
- [[list_provider_models]] - code - app/ai_client.py
- [[loadWords]] - code - app/static/app.js
- [[lookupWord]] - code - app/static/app.js
- [[lookup_full_dict]] - code - app/offline_full_dict.py
- [[lookup_full_dict_bulk]] - code - app/offline_full_dict.py
- [[normalize_unicode]] - code - app/parsers.py
- [[parse_json_from_llm]] - code - app/ai_client.py
- [[redact_secret]] - code - app/ai_client.py
- [[refreshAiModels]] - code - app/static/app.js
- [[resolve_effective_ai_config]] - code - app/ai_client.py
- [[sanitize_api_key]] - code - app/ai_client.py
- [[sanitize_input_text]] - code - app/main.py
- [[saveCurrentThesaurusToDeck]] - code - app/static/app.js
- [[save_document]] - code - app/database.py
- [[save_words]] - code - app/database.py
- [[searchThesaurus]] - code - app/static/app.js
- [[split_into_sentences]] - code - app/parsers.py
- [[startUpload]] - code - app/static/app.js
- [[startup_event]] - code - app/main.py
- [[submitManualWord]] - code - app/static/app.js
- [[testGeminiKey]] - code - app/static/app.js
- [[test_ai_connection]] - code - app/ai_client.py
- [[translate_text_gtx_single]] - code - app/main.py
- [[unhyphenate_text]] - code - app/parsers.py
- [[validate_base_url]] - code - app/ai_client.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Multi-Provider_AI_Gateway
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_Thread-Safe LRU Cache]]
- 1 edge to [[_COMMUNITY_Theme, Font & Background UI]]
- 1 edge to [[_COMMUNITY_Due Queue & Theme Sync]]
- 1 edge to [[_COMMUNITY_Study Review Stats Sync]]
- 1 edge to [[_COMMUNITY_FSRS v5 Cognitive Engine]]

## Top bridge nodes
- [[get_db_context]] - degree 9, connects to 3 communities
- [[GET apitranslate]] - degree 8, connects to 1 community
- [[AI_PROVIDERS_CONFIG]] - degree 2, connects to 1 community