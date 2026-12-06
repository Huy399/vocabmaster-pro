---
type: community
cohesion: 0.22
members: 10
---

# Thread-Safe LRU Cache

**Cohesion:** 0.22 - loosely connected
**Members:** 10 nodes

## Members
- [[dot-__contains__()]] - code - app/main.py
- [[dot-__getitem__()]] - code - app/main.py
- [[dot-__init__()]] - code - app/main.py
- [[dot-__len__()]] - code - app/main.py
- [[dot-__setitem__()]] - code - app/main.py
- [[dot-get()]] - code - app/main.py
- [[dot-test_lru_cache_eviction_under_stress()]] - code - test_edge_stress.py
- [[Cache LRU thread-safe với OrderedDict, tự động loại bỏ entry cũ nhất khi đầy.]] - rationale - app/main.py
- [[Kiểm tra LRU cache tự động loại bỏ phần tử cũ khi đầy tải.]] - rationale - test_edge_stress.py
- [[LRUCache]] - code - app/main.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Thread-Safe_LRU_Cache
SORT file.name ASC
```

## Connections to other communities
- 2 edges to [[_COMMUNITY_SRS Boundary Stress Tests]]
- 1 edge to [[_COMMUNITY_FastAPI REST Endpoints]]
- 1 edge to [[_COMMUNITY_TTS Audio & Toast Feedback]]
- 1 edge to [[_COMMUNITY_Multi-Provider AI Gateway]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[LRUCache]] - degree 13, connects to 5 communities
- [[dot-test_lru_cache_eviction_under_stress()]] - degree 4, connects to 1 community