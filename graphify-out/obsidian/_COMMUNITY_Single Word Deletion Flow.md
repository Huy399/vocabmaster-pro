---
type: community
cohesion: 0.67
members: 3
---

# Single Word Deletion Flow

**Cohesion:** 0.67 - moderately connected
**Members:** 3 nodes

## Members
- [[DELETE apiwords{word_id}]] - code - app/main.py
- [[deleteWord]] - code - app/static/app.js
- [[delete_word_by_id]] - code - app/database.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Single_Word_Deletion_Flow
SORT file.name ASC
```
