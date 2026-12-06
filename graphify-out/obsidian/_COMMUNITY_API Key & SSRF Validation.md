---
type: community
cohesion: 0.22
members: 11
---

# API Key & SSRF Validation

**Cohesion:** 0.22 - loosely connected
**Members:** 11 nodes

## Members
- [[dot-test_redact_secret()]] - code - test_ai_api_key.py
- [[dot-test_sanitize_api_key_rejects_non_ascii()]] - code - test_ai_api_key.py
- [[dot-test_sanitize_api_key_strips_bearer_quotes_newlines_and_zero_width()]] - code - test_ai_api_key.py
- [[dot-test_validate_base_url_allows_valid_http_localhost_and_https()]] - code - test_ai_api_key.py
- [[dot-test_validate_base_url_blocks_ssrf_and_invalid_schemes()]] - code - test_ai_api_key.py
- [[Strip quotes, whitespace, zero-width chars, CRLF, and leading Bearer; reject…]] - rationale - app/ai_client.py
- [[TestKeySanitizationAndSSRF]] - code - test_ai_api_key.py
- [[Validate and normalize custom OpenAI-compatible base URL, blocking cloud…]] - rationale - app/ai_client.py
- [[parametrize]] - code
- [[sanitize_api_key()]] - code - app/ai_client.py
- [[validate_base_url()]] - code - app/ai_client.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/API_Key__SSRF_Validation
SORT file.name ASC
```

## Connections to other communities
- 7 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 3 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 2 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 1 edge to [[_COMMUNITY_Smart Translation & Context NLP]]
- 1 edge to [[_COMMUNITY_Provider & Model Normalization]]
- 1 edge to [[_COMMUNITY_AI HTTP Test Mocks]]

## Top bridge nodes
- [[sanitize_api_key()]] - degree 9, connects to 4 communities
- [[validate_base_url()]] - degree 8, connects to 3 communities
- [[TestKeySanitizationAndSSRF]] - degree 7, connects to 2 communities
- [[parametrize]] - degree 2, connects to 1 community
- [[dot-test_redact_secret()]] - degree 2, connects to 1 community