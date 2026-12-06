---
type: community
cohesion: 0.50
members: 4
---

# Definition-Level POS Matching

**Cohesion:** 0.50 - moderately connected
**Members:** 4 nodes

## Members
- [[Kiểm tra tính tương thích từ loại ở cấp độ định nghĩa (Definition-level POS…]] - rationale - app/vocab_engine.py
- [[Trích xuất từ loại ưu tiên (primary POS) từ định nghĩa Datamuse…]] - rationale - app/vocab_engine.py
- [[extract_primary_pos_from_defs()]] - code - app/vocab_engine.py
- [[is_strict_pos_compatible()]] - code - app/vocab_engine.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Definition-Level_POS_Matching
SORT file.name ASC
```

## Connections to other communities
- 3 edges to [[_COMMUNITY_Smart Translation & Context NLP]]

## Top bridge nodes
- [[is_strict_pos_compatible()]] - degree 4, connects to 1 community
- [[extract_primary_pos_from_defs()]] - degree 3, connects to 1 community