---
type: community
cohesion: 0.07
members: 39
---

# FastAPI REST Endpoints

**Cohesion:** 0.07 - loosely connected
**Members:** 39 nodes

## Members
- [[API Tra cứu Từ điển Đa chiều, Từ đồng nghĩa & Trái nghĩa kèm nghĩa Tiếng Việt.]] - rationale - app/main.py
- [[Dọn dẹp các bản ghi XSS payload thử nghiệm còn sót lại trong DB.]] - rationale - app/main.py
- [[FastAPI Server for Vocabulary Learning Web Application.]] - rationale - app/main.py
- [[Return custom background uploads directory, honoring VOCAB_DATA_DIR if set.]] - rationale - app/main.py
- [[Return provider metadata and boolean server key status (never exposing raw…]] - rationale - app/ai_client.py
- [[Serve custom uploaded background files from VOCAB_DATA_DIRuploads or…]] - rationale - app/main.py
- [[Trả về metadata các nhà cung cấp AI và trạng thái server key (chỉ boolean).]] - rationale - app/main.py
- [[UploadFile]] - code
- [[api_delete_background()]] - code - app/main.py
- [[api_get_ai_providers()]] - code - app/main.py
- [[api_get_document_detail()]] - code - app/main.py
- [[api_get_documents()]] - code - app/main.py
- [[api_get_due_words()]] - code - app/main.py
- [[api_get_stats()]] - code - app/main.py
- [[api_health()]] - code - app/main.py
- [[api_thesaurus()]] - code - app/main.py
- [[api_upload_background()]] - code - app/main.py
- [[cleanup_adversarial_records()]] - code - app/main.py
- [[collections]] - concept
- [[fastapi]] - concept
- [[fastapi_middleware_cors]] - concept
- [[fastapi_middleware_gzip]] - concept
- [[fastapi_responses]] - concept
- [[fastapi_staticfiles]] - concept
- [[get]] - code
- [[get_providers_metadata()]] - code - app/ai_client.py
- [[get_uploads_dir()]] - code - app/main.py
- [[hmac]] - concept
- [[main.py]] - code - app/main.py
- [[middleware]] - code
- [[on_event]] - code
- [[pydantic]] - concept
- [[rate_limit_middleware()]] - code - app/main.py
- [[serve_uploaded_file()]] - code - app/main.py
- [[shutil]] - concept
- [[smart_cache_middleware()]] - code - app/main.py
- [[starlette_concurrency]] - concept
- [[startup_event()]] - code - app/main.py
- [[urllib_parse]] - concept

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/FastAPI_REST_Endpoints
SORT file.name ASC
```

## Connections to other communities
- 20 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 17 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 13 edges to [[_COMMUNITY_Pydantic API Payloads]]
- 10 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 9 edges to [[_COMMUNITY_Bulk Delete & DB Clearing]]
- 8 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 5 edges to [[_COMMUNITY_Provider & Model Normalization]]
- 4 edges to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 4 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 3 edges to [[_COMMUNITY_Input Sanitization & Translate]]
- 2 edges to [[_COMMUNITY_API Key & SSRF Validation]]
- 2 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 2 edges to [[_COMMUNITY_Google TTS Proxy & Root]]
- 1 edge to [[_COMMUNITY_Thread-Safe LRU Cache]]
- 1 edge to [[_COMMUNITY_Smart Distractor Generator]]
- 1 edge to [[_COMMUNITY_Chunked AI Vocab Extraction]]

## Top bridge nodes
- [[main.py]] - degree 112, connects to 16 communities
- [[api_thesaurus()]] - degree 6, connects to 3 communities
- [[get]] - degree 10, connects to 2 communities
- [[get_providers_metadata()]] - degree 6, connects to 2 communities
- [[api_upload_background()]] - degree 4, connects to 1 community