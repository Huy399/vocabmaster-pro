---
type: community
cohesion: 0.40
members: 5
---

# File Drop-Zone Upload UI

**Cohesion:** 0.40 - moderately connected
**Members:** 5 nodes

## Members
- [[formatFileSize()]] - code - app/static/app.js
- [[handleFileSelect()]] - code - app/static/app.js
- [[initUploadDropZone()]] - code - app/static/app.js
- [[openUploadModal()]] - code - app/static/app.js
- [[setSelectedUploadFile()]] - code - app/static/app.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/File_Drop-Zone_Upload_UI
SORT file.name ASC
```

## Connections to other communities
- 5 edges to [[_COMMUNITY_Theme, Font & Background UI]]
- 2 edges to [[_COMMUNITY_Vocab Table & SRS UI]]
- 1 edge to [[_COMMUNITY_Client AI Header & Keys]]

## Top bridge nodes
- [[openUploadModal()]] - degree 4, connects to 3 communities
- [[setSelectedUploadFile()]] - degree 5, connects to 2 communities
- [[initUploadDropZone()]] - degree 3, connects to 1 community
- [[formatFileSize()]] - degree 2, connects to 1 community
- [[handleFileSelect()]] - degree 2, connects to 1 community