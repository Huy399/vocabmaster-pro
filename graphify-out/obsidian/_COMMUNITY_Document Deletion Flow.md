---
type: community
cohesion: 0.67
members: 3
---

# Document Deletion Flow

**Cohesion:** 0.67 - moderately connected
**Members:** 3 nodes

## Members
- [[DELETE apidocuments{doc_id}]] - code - app/main.py
- [[deleteCurrentDocument]] - code - app/static/app.js
- [[delete_document_by_id]] - code - app/database.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Document_Deletion_Flow
SORT file.name ASC
```
