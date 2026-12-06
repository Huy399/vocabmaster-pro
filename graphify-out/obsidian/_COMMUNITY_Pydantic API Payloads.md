---
type: community
cohesion: 0.17
members: 16
---

# Pydantic API Payloads

**Cohesion:** 0.17 - loosely connected
**Members:** 16 nodes

## Members
- [[AIKeyTestPayload]] - code - app/main.py
- [[AIModelsListPayload]] - code - app/main.py
- [[BaseModel]] - code
- [[Bí danh cho endpoint thêm từ thủ công RESTful POST apiwords.]] - rationale - app/main.py
- [[GeminiKeyPayload]] - code - app/main.py
- [[ManualWordPayload]] - code - app/main.py
- [[ReviewPayload]] - code - app/main.py
- [[SmartTranslatePayload]] - code - app/main.py
- [[Tải danh sách model khả dụng trực tiếp từ nhà cung cấp AI.]] - rationale - app/main.py
- [[api_add_manual_word()]] - code - app/main.py
- [[api_add_word()]] - code - app/main.py
- [[api_list_ai_models()]] - code - app/main.py
- [[api_review_word()]] - code - app/main.py
- [[post]] - code
- [[test_ai_key()]] - code - app/main.py
- [[test_gemini_key()]] - code - app/main.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Pydantic_API_Payloads
SORT file.name ASC
```

## Connections to other communities
- 13 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 6 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 3 edges to [[_COMMUNITY_Provider & Model Normalization]]
- 3 edges to [[_COMMUNITY_Chunked AI Vocab Extraction]]
- 2 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 2 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 1 edge to [[_COMMUNITY_Input Sanitization & Translate]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_Smart Distractor Generator]]

## Top bridge nodes
- [[api_list_ai_models()]] - degree 8, connects to 4 communities
- [[api_add_manual_word()]] - degree 7, connects to 4 communities
- [[test_ai_key()]] - degree 7, connects to 4 communities
- [[test_gemini_key()]] - degree 7, connects to 4 communities
- [[post]] - degree 9, connects to 3 communities