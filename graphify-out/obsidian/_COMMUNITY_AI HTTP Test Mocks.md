---
type: community
cohesion: 0.09
members: 42
---

# AI HTTP Test Mocks

**Cohesion:** 0.09 - loosely connected
**Members:** 42 nodes

## Members
- [[dot-__init__()_2]] - code - test_ai_api_key.py
- [[dot-__init__()_3]] - code - test_ai_api_key.py
- [[dot-get()_1]] - code - test_ai_api_key.py
- [[dot-json()]] - code - test_ai_api_key.py
- [[dot-post()]] - code - test_ai_api_key.py
- [[dot-test_gemini_http_error_statuses_and_redaction()]] - code - test_ai_api_key.py
- [[dot-test_gemini_test_connection_self_heals_from_404_via_live_models()]] - code - test_ai_api_key.py
- [[dot-test_get_providers_returns_all_expected_and_never_leaks_env_keys()]] - code - test_ai_api_key.py
- [[dot-test_header_only_key_works_without_422()]] - code - test_ai_api_key.py
- [[dot-test_invalid_gemini_key_400_aborts_immediately_without_retrying_fallbacks()]] - code - test_ai_api_key.py
- [[dot-test_list_gemini_models_filters_non_chat_and_legacy_and_redacts_key()]] - code - test_ai_api_key.py
- [[dot-test_list_openai_compat_models_filters_and_blocks_ssrf()]] - code - test_ai_api_key.py
- [[dot-test_openai_groq_and_custom_providers_test_key()]] - code - test_ai_api_key.py
- [[dot-test_secret_redacted_on_network_exception()]] - code - test_ai_api_key.py
- [[dot-test_thesaurus_offline_cache_does_not_shadow_subsequent_ai_lookup()]] - code - test_ai_api_key.py
- [[dot-test_translate_smart_falls_back_cleanly_to_offline_without_leaking_key()]] - code - test_ai_api_key.py
- [[dot-test_translate_smart_uses_ai_when_key_header_provided()]] - code - test_ai_api_key.py
- [[dot-test_upload_aborts_early_on_auth_failure_and_falls_back_to_offline()]] - code - test_ai_api_key.py
- [[dot-test_upload_accepts_multi_provider_headers_and_returns_ai_mode()]] - code - test_ai_api_key.py
- [[Any_5]] - code
- [[FakeHTTPResponse]] - code - test_ai_api_key.py
- [[FakeHTTPSession]] - code - test_ai_api_key.py
- [[Minimal deterministic HTTP response mock.]] - rationale - test_ai_api_key.py
- [[TestLiveModelDiscoveryAndSelfHealing]] - code - test_ai_api_key.py
- [[TestProvidersAndKeyTestingEndpoints]] - code - test_ai_api_key.py
- [[TestSmartTranslateAI]] - code - test_ai_api_key.py
- [[TestThesaurusAIAndCacheSeparation]] - code - test_ai_api_key.py
- [[TestUploadAIHeadersAndEarlyAuthAbort]] - code - test_ai_api_key.py
- [[Thread-safe mocked requests.Session recording all calls.]] - rationale - test_ai_api_key.py
- [[handler()_12]] - code - test_ai_api_key.py
- [[handler()_10]] - code - test_ai_api_key.py
- [[handler()_11]] - code - test_ai_api_key.py
- [[handler()_2]] - code - test_ai_api_key.py
- [[handler()]] - code - test_ai_api_key.py
- [[handler()_1]] - code - test_ai_api_key.py
- [[handler()_3]] - code - test_ai_api_key.py
- [[handler()_4]] - code - test_ai_api_key.py
- [[handler()_6]] - code - test_ai_api_key.py
- [[handler()_5]] - code - test_ai_api_key.py
- [[handler()_7]] - code - test_ai_api_key.py
- [[handler()_9]] - code - test_ai_api_key.py
- [[handler()_8]] - code - test_ai_api_key.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/AI_HTTP_Test_Mocks
SORT file.name ASC
```

## Connections to other communities
- 7 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 1 edge to [[_COMMUNITY_API Key & SSRF Validation]]

## Top bridge nodes
- [[FakeHTTPSession]] - degree 18, connects to 1 community
- [[FakeHTTPResponse]] - degree 16, connects to 1 community
- [[TestProvidersAndKeyTestingEndpoints]] - degree 7, connects to 1 community
- [[dot-test_gemini_http_error_statuses_and_redaction()]] - degree 5, connects to 1 community
- [[TestLiveModelDiscoveryAndSelfHealing]] - degree 4, connects to 1 community