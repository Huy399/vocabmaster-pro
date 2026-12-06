---
type: community
cohesion: 0.29
members: 7
---

# Admin-Key Protected Bulk Actions

**Cohesion:** 0.29 - loosely connected
**Members:** 7 nodes

## Members
- [[DELETE apidocuments]] - code - app/main.py
- [[DELETE apiwords]] - code - app/main.py
- [[_require_admin_key]] - code - app/main.py
- [[clearAllDocuments]] - code - app/static/app.js
- [[clearAllWords]] - code - app/static/app.js
- [[clear_all_documents_db]] - code - app/database.py
- [[clear_all_words_db]] - code - app/database.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Admin-Key_Protected_Bulk_Actions
SORT file.name ASC
```
