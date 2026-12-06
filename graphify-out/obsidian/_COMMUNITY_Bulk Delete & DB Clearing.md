---
type: community
cohesion: 0.16
members: 14
---

# Bulk Delete & DB Clearing

**Cohesion:** 0.16 - loosely connected
**Members:** 14 nodes

## Members
- [[dot-setUp()]] - code - test_e2e_vocabmaster.py
- [[Enforce X-Admin-Key on destructive bulk endpoints when ADMIN_API_KEY is…]] - rationale - app/main.py
- [[Xóa một tài liệu và gỡ liên kết từ vựng, bảo toàn từ vựng và lịch sử ôn tập của…]] - rationale - app/database.py
- [[Xóa sạch toàn bộ tài liệu đã tải lên trong database.]] - rationale - app/database.py
- [[Xóa sạch toàn bộ từ vựng và nhật ký ôn tập trong database.]] - rationale - app/database.py
- [[_require_admin_key()]] - code - app/main.py
- [[api_clear_all_documents()]] - code - app/main.py
- [[api_clear_all_words()]] - code - app/main.py
- [[api_delete_document()]] - code - app/main.py
- [[api_delete_word()]] - code - app/main.py
- [[clear_all_documents_db()]] - code - app/database.py
- [[clear_all_words_db()]] - code - app/database.py
- [[delete]] - code
- [[delete_document_by_id()]] - code - app/database.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Bulk_Delete__DB_Clearing
SORT file.name ASC
```

## Connections to other communities
- 9 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 7 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 2 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_E2E Isolated Test Fixture]]

## Top bridge nodes
- [[clear_all_documents_db()]] - degree 7, connects to 3 communities
- [[clear_all_words_db()]] - degree 7, connects to 3 communities
- [[delete_document_by_id()]] - degree 5, connects to 2 communities
- [[api_delete_word()]] - degree 3, connects to 2 communities
- [[delete]] - degree 5, connects to 1 community