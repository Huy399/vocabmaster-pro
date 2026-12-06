---
type: community
cohesion: 0.33
members: 6
---

# TTS Audio & Toast Feedback

**Cohesion:** 0.33 - loosely connected
**Members:** 6 nodes

## Members
- [[GET apitts]] - code - app/main.py
- [[UIverse Loaders, Tooltips & Wave Toasts]] - code - app/static/css/uiverse-feedback.css
- [[showToast]] - code - app/static/app.js
- [[showToastEffect]] - code - app/static/js/ui-motion.js
- [[speakText]] - code - app/static/app.js
- [[triggerAudioWave]] - code - app/static/js/ui-motion.js

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/TTS_Audio__Toast_Feedback
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_Thread-Safe LRU Cache]]
- 1 edge to [[_COMMUNITY_Study Review Stats Sync]]
- 1 edge to [[_COMMUNITY_UIverse CSS Design System]]

## Top bridge nodes
- [[UIverse Loaders, Tooltips & Wave Toasts]] - degree 4, connects to 2 communities
- [[GET apitts]] - degree 2, connects to 1 community