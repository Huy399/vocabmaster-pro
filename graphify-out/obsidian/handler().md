---
source_file: "test_ai_api_key.py"
type: "code"
community: "AI HTTP Test Mocks"
location: "L281"
tags:
  - graphify/code
  - graphify/INFERRED
  - community/AI_HTTP_Test_Mocks
---

# handler()

## Connections
- [[dot-get()_1]] - `calls` [EXTRACTED]
- [[dot-post()]] - `calls` [EXTRACTED]
- [[dot-test_gemini_http_error_statuses_and_redaction()]] - `indirect_call` [INFERRED]
- [[dot-test_gemini_test_connection_self_heals_from_404_via_live_models()]] - `indirect_call` [INFERRED]
- [[dot-test_header_only_key_works_without_422()]] - `indirect_call` [INFERRED]
- [[dot-test_invalid_gemini_key_400_aborts_immediately_without_retrying_fallbacks()]] - `indirect_call` [INFERRED]
- [[dot-test_list_gemini_models_filters_non_chat_and_legacy_and_redacts_key()]] - `indirect_call` [INFERRED]
- [[dot-test_list_openai_compat_models_filters_and_blocks_ssrf()]] - `indirect_call` [INFERRED]
- [[dot-test_openai_groq_and_custom_providers_test_key()]] - `indirect_call` [INFERRED]
- [[dot-test_secret_redacted_on_network_exception()]] - `indirect_call` [INFERRED]
- [[dot-test_thesaurus_offline_cache_does_not_shadow_subsequent_ai_lookup()]] - `indirect_call` [INFERRED]
- [[dot-test_translate_smart_falls_back_cleanly_to_offline_without_leaking_key()]] - `indirect_call` [INFERRED]
- [[dot-test_translate_smart_uses_ai_when_key_header_provided()]] - `indirect_call` [INFERRED]
- [[dot-test_upload_aborts_early_on_auth_failure_and_falls_back_to_offline()]] - `indirect_call` [INFERRED]
- [[dot-test_upload_accepts_multi_provider_headers_and_returns_ai_mode()]] - `indirect_call` [INFERRED]
- [[FakeHTTPResponse]] - `calls` [EXTRACTED]

#graphify/code #graphify/INFERRED #community/AI_HTTP_Test_Mocks