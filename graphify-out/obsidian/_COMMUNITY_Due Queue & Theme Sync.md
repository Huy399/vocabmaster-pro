---
type: community
cohesion: 0.25
members: 8
---

# Due Queue & Theme Sync

**Cohesion:** 0.25 - loosely connected
**Members:** 8 nodes

## Members
- [[GET apiwordsdue]] - code - app/main.py
- [[bindThemeToggle]] - code - app/static/js/ui-motion.js
- [[filterVocabTable]] - code - app/static/app.js
- [[get_due_words]] - code - app/database.py
- [[initSrsSession]] - code - app/static/app.js
- [[setThemeMode]] - code - app/static/app.js
- [[setVocabFilterTab]] - code - app/static/js/ui-motion.js
- [[window.VocabUI Controller]] - code - app/static/js/ui-motion.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Due_Queue__Theme_Sync
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_Multi-Provider AI Gateway]]
- 1 edge to [[_COMMUNITY_UIverse CSS Design System]]

## Top bridge nodes
- [[window.VocabUI Controller]] - degree 4, connects to 1 community
- [[get_due_words]] - degree 2, connects to 1 community