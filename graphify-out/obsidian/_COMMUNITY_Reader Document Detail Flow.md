---
type: community
cohesion: 0.67
members: 3
---

# Reader Document Detail Flow

**Cohesion:** 0.67 - moderately connected
**Members:** 3 nodes

## Members
- [[GET apidocuments{doc_id}]] - code - app/main.py
- [[get_document_by_id]] - code - app/database.py
- [[loadReaderDoc]] - code - app/static/app.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Reader_Document_Detail_Flow
SORT file.name ASC
```
