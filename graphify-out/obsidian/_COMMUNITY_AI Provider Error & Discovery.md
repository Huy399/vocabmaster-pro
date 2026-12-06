---
type: community
cohesion: 0.16
members: 26
---

# AI Provider Error & Discovery

**Cohesion:** 0.16 - loosely connected
**Members:** 26 nodes

## Members
- [[Any]] - code
- [[Call the configured AI provider and return (parsed_json, used_model,…]] - rationale - app/ai_client.py
- [[Extract (status, message, raw_text) from a Google Gemini error response.]] - rationale - app/ai_client.py
- [[Fetch currently available chattext models live from the provider's models…]] - rationale - app/ai_client.py
- [[Map OpenAI-compatible HTTP status codes to clear Vietnamese error messages.]] - rationale - app/ai_client.py
- [[Redact API key occurrences from text to prevent secret leakage.]] - rationale - app/ai_client.py
- [[Resolve effective provider, model, base_url, and sanitized key (client or env…]] - rationale - app/ai_client.py
- [[Response]] - code
- [[Return True if Gemini response indicates an invalidrejected API key (stop…]] - rationale - app/ai_client.py
- [[Return a shared fallback requests.Session if caller did not pass one.]] - rationale - app/ai_client.py
- [[Session]] - code
- [[Sort Gemini models so active Gemini 3.x  Gemini 4 models rank ahead of older…]] - rationale - app/ai_client.py
- [[Unified multi-provider AI client for VocabMaster Pro. Supports Google Gemini…]] - rationale - app/ai_client.py
- [[Validate credentials & test connectivity for the selected AI provider.]] - rationale - app/ai_client.py
- [[_extract_google_error_info()]] - code - app/ai_client.py
- [[_gemini_model_sort_key()]] - code - app/ai_client.py
- [[_get_default_session()]] - code - app/ai_client.py
- [[_is_gemini_auth_error()]] - code - app/ai_client.py
- [[_map_openai_compat_error()]] - code - app/ai_client.py
- [[ai_client.py]] - code - app/ai_client.py
- [[call_ai_json()]] - code - app/ai_client.py
- [[ipaddress]] - concept
- [[list_provider_models()]] - code - app/ai_client.py
- [[redact_secret()]] - code - app/ai_client.py
- [[resolve_effective_ai_config()]] - code - app/ai_client.py
- [[test_ai_connection()]] - code - app/ai_client.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/AI_Provider_Error__Discovery
SORT file.name ASC
```

## Connections to other communities
- 13 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 10 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 9 edges to [[_COMMUNITY_Provider & Model Normalization]]
- 9 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 8 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 7 edges to [[_COMMUNITY_API Key & SSRF Validation]]
- 6 edges to [[_COMMUNITY_Pydantic API Payloads]]
- 2 edges to [[_COMMUNITY_Chunked AI Vocab Extraction]]
- 1 edge to [[_COMMUNITY_SQLite Database CRUD]]
- 1 edge to [[_COMMUNITY_108K Offline Dictionary & GTX]]

## Top bridge nodes
- [[ai_client.py]] - degree 32, connects to 8 communities
- [[redact_secret()]] - degree 17, connects to 6 communities
- [[resolve_effective_ai_config()]] - degree 16, connects to 6 communities
- [[test_ai_connection()]] - degree 19, connects to 5 communities
- [[call_ai_json()]] - degree 20, connects to 4 communities