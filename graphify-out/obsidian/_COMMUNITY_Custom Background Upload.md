---
type: community
cohesion: 1.00
members: 2
---

# Custom Background Upload

**Cohesion:** 1.00 - tightly connected
**Members:** 2 nodes

## Members
- [[POST apiupload-background]] - code - app/main.py
- [[handleBackgroundUpload]] - code - app/static/app.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Custom_Background_Upload
SORT file.name ASC
```
