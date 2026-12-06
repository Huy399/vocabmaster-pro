---
type: community
cohesion: 0.15
members: 15
---

# Chunked AI Vocab Extraction

**Cohesion:** 0.15 - loosely connected
**Members:** 15 nodes

## Members
- [[Detect whether an AI error message indicates authenticationkey rejection.]] - rationale - app/vocab_engine.py
- [[Dịch đa tầng (Multi-Tier Translation Engine) Android Client - GTX Web -…]] - rationale - app/vocab_engine.py
- [[Lấy hoặc tạo HTTP Session tái sử dụng với connection pooling.]] - rationale - app/vocab_engine.py
- [[Normalize parsed JSON from LLM into a list of vocabulary item dicts.]] - rationale - app/vocab_engine.py
- [[Phân tích một đoạn văn bản độc lập bằng Gemini AI (tương thích ngược).]] - rationale - app/vocab_engine.py
- [[Session_1]] - code
- [[_build_vocab_extraction_prompt()]] - code - app/vocab_engine.py
- [[_call_gtx_service()]] - code - app/vocab_engine.py
- [[_coerce_vocab_items_list()]] - code - app/vocab_engine.py
- [[_fetch_dm()]] - code - app/vocab_engine.py
- [[_is_auth_error_msg()]] - code - app/vocab_engine.py
- [[_run_chunk()]] - code - app/vocab_engine.py
- [[get_http_session()]] - code - app/vocab_engine.py
- [[process_single_gemini_chunk()]] - code - app/vocab_engine.py
- [[translate_chunk_gtx()]] - code - app/vocab_engine.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Chunked_AI_Vocab_Extraction
SORT file.name ASC
```

## Connections to other communities
- 15 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 3 edges to [[_COMMUNITY_Pydantic API Payloads]]
- 3 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 2 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 1 edge to [[_COMMUNITY_FastAPI REST Endpoints]]
- 1 edge to [[_COMMUNITY_Google TTS Proxy & Root]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_Offline Fallback Resilience Tests]]

## Top bridge nodes
- [[get_http_session()]] - degree 16, connects to 5 communities
- [[translate_chunk_gtx()]] - degree 9, connects to 4 communities
- [[process_single_gemini_chunk()]] - degree 7, connects to 2 communities
- [[_run_chunk()]] - degree 6, connects to 2 communities
- [[_coerce_vocab_items_list()]] - degree 5, connects to 1 community