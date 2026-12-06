---
type: community
cohesion: 0.22
members: 10
---

# Study Review Stats Sync

**Cohesion:** 0.22 - loosely connected
**Members:** 10 nodes

## Members
- [[GET apistats]] - code - app/main.py
- [[POST apiwordsreview]] - code - app/main.py
- [[checkFillAnswer]] - code - app/static/app.js
- [[get_stats]] - code - app/database.py
- [[handleMatchCardClick]] - code - app/static/app.js
- [[loadStats]] - code - app/static/app.js
- [[rateCard]] - code - app/static/app.js
- [[selectQuizAnswer]] - code - app/static/app.js
- [[submitSrsReview]] - code - app/static/app.js
- [[triggerCelebrateBurst]] - code - app/static/js/ui-motion.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Study_Review_Stats_Sync
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_Multi-Provider AI Gateway]]
- 1 edge to [[_COMMUNITY_FSRS v5 Cognitive Engine]]
- 1 edge to [[_COMMUNITY_TTS Audio & Toast Feedback]]

## Top bridge nodes
- [[POST apiwordsreview]] - degree 6, connects to 1 community
- [[triggerCelebrateBurst]] - degree 4, connects to 1 community
- [[get_stats]] - degree 2, connects to 1 community