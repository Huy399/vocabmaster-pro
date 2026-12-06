---
type: community
cohesion: 0.40
members: 5
---

# Input Sanitization & Translate

**Cohesion:** 0.40 - moderately connected
**Members:** 5 nodes

## Members
- [[Khử độc an toàn dữ liệu đầu vào chống tấn công XSS, Script Injection, event…]] - rationale - app/main.py
- [[Nâng cấp dịch toàn diện Hỗ trợ cả word=... và text=... Hỗ trợ từ đơn, cụm từ…]] - rationale - app/main.py
- [[Request]] - code
- [[api_translate_word()]] - code - app/main.py
- [[sanitize_input_text()]] - code - app/main.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Input_Sanitization__Translate
SORT file.name ASC
```

## Connections to other communities
- 3 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 3 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 2 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 1 edge to [[_COMMUNITY_Pydantic API Payloads]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[sanitize_input_text()]] - degree 6, connects to 4 communities
- [[api_translate_word()]] - degree 9, connects to 3 communities