---
type: community
cohesion: 0.13
members: 21
---

# Gemini JSON Parser Tests

**Cohesion:** 0.13 - loosely connected
**Members:** 21 nodes

## Members
- [[dot-test_extract_gemini_text_skips_thought_parts()]] - code - test_ai_api_key.py
- [[dot-test_parse_json_from_llm_strips_fences_and_prose()]] - code - test_ai_api_key.py
- [[Automated Verification Suite for Multi-Provider AI API Key, Security & Routing.…]] - rationale - test_ai_api_key.py
- [[Clear in-memory thesaurus & rate limit caches between tests.]] - rationale - test_ai_api_key.py
- [[Ensure host AI env variables do not leak into deterministic tests.]] - rationale - test_ai_api_key.py
- [[Factory fixture to patch HTTP sessions across main, vocab_engine, and ai_client.]] - rationale - test_ai_api_key.py
- [[Safely extract non-thought text from Gemini generateContent JSON response.]] - rationale - app/ai_client.py
- [[Strip markdown code fences  surrounding prose and parse JSON from an LLM…]] - rationale - app/ai_client.py
- [[TestGeminiThinkingAndJsonParsing]] - code - test_ai_api_key.py
- [[Use an isolated temporary SQLite DB for endpoint tests.]] - rationale - test_ai_api_key.py
- [[_apply()]] - code - test_ai_api_key.py
- [[clean_ai_env()]] - code - test_ai_api_key.py
- [[clear_caches()]] - code - test_ai_api_key.py
- [[client()]] - code - test_ai_api_key.py
- [[extract_gemini_text()]] - code - app/ai_client.py
- [[fixture]] - code
- [[isolated_db()]] - code - test_ai_api_key.py
- [[parse_json_from_llm()]] - code - app/ai_client.py
- [[patch_http_session()]] - code - test_ai_api_key.py
- [[test_ai_api_key.py]] - code - test_ai_api_key.py
- [[unittest_mock]] - concept

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Gemini_JSON_Parser_Tests
SORT file.name ASC
```

## Connections to other communities
- 10 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 7 edges to [[_COMMUNITY_AI HTTP Test Mocks]]
- 6 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 3 edges to [[_COMMUNITY_API Key & SSRF Validation]]
- 3 edges to [[_COMMUNITY_Provider & Model Normalization]]
- 3 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 2 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 2 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 1 edge to [[_COMMUNITY_Lexical Benchmark Runner]]

## Top bridge nodes
- [[test_ai_api_key.py]] - degree 39, connects to 9 communities
- [[parse_json_from_llm()]] - degree 8, connects to 2 communities
- [[extract_gemini_text()]] - degree 6, connects to 2 communities
- [[isolated_db()]] - degree 4, connects to 1 community
- [[unittest_mock]] - degree 2, connects to 1 community