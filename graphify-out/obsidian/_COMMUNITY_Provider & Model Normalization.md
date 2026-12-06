---
type: community
cohesion: 0.19
members: 13
---

# Provider & Model Normalization

**Cohesion:** 0.19 - loosely connected
**Members:** 13 nodes

## Members
- [[dot-test_provider_and_model_normalization()]] - code - test_ai_api_key.py
- [[Chuẩn hóa tên model Gemini và trả về danh sách fallback hợp lệ.]] - rationale - app/vocab_engine.py
- [[Lowercase provider ID and default unknown values to 'gemini'.]] - rationale - app/ai_client.py
- [[Normalize Gemini model name, delegating to app.ai_client.normalize_model.]] - rationale - app/main.py
- [[Normalize model ID per provider, mapping legacy Gemini aliases and validating…]] - rationale - app/ai_client.py
- [[Resolve (provider, api_key, model, base_url) prioritizing AI HTTP headers with…]] - rationale - app/main.py
- [[Return ordered list of Gemini models starting with preferred normalized model.]] - rationale - app/ai_client.py
- [[_extract_ai_request_config()]] - code - app/main.py
- [[_normalize_gemini_model()]] - code - app/main.py
- [[_resolve_gemini_models()]] - code - app/vocab_engine.py
- [[normalize_model()]] - code - app/ai_client.py
- [[normalize_provider()]] - code - app/ai_client.py
- [[resolve_gemini_fallback_models()]] - code - app/ai_client.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Provider__Model_Normalization
SORT file.name ASC
```

## Connections to other communities
- 9 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 5 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 5 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 3 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 3 edges to [[_COMMUNITY_Pydantic API Payloads]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_API Key & SSRF Validation]]

## Top bridge nodes
- [[normalize_model()]] - degree 12, connects to 4 communities
- [[normalize_provider()]] - degree 10, connects to 4 communities
- [[_extract_ai_request_config()]] - degree 10, connects to 4 communities
- [[resolve_gemini_fallback_models()]] - degree 9, connects to 3 communities
- [[dot-test_provider_and_model_normalization()]] - degree 4, connects to 1 community