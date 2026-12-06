---
type: community
cohesion: 0.14
members: 25
---

# FSRS v5 Cognitive Engine

**Cohesion:** 0.14 - loosely connected
**Members:** 25 nodes

## Members
- [[dot-__init__()_1]] - code - app/srs.py
- [[dot-_safe_float()]] - code - app/srs.py
- [[dot-evaluate()]] - code - app/srs.py
- [[dot-init_difficulty()]] - code - app/srs.py
- [[dot-next_difficulty()]] - code - app/srs.py
- [[dot-next_forget_stability()]] - code - app/srs.py
- [[dot-next_interval()]] - code - app/srs.py
- [[dot-next_recall_stability()]] - code - app/srs.py
- [[dot-retrievability()]] - code - app/srs.py
- [[Any_3]] - code
- [[Cập nhật Stability khi Recall thành công.]] - rationale - app/srs.py
- [[Cập nhật Stability khi bị quên (Lapse).]] - rationale - app/srs.py
- [[Cập nhật độ khó mới kèm hiện tượng hồi quy trung bình.]] - rationale - app/srs.py
- [[FSRSEngine]] - code - app/srs.py
- [[FSRSRating]] - code - app/srs.py
- [[Tính chu kỳ ngày ôn kế tiếp I = f(S, R_target).]] - rationale - app/srs.py
- [[Xác suất nhớ tại thời điểm t ngày R(t, S).]] - rationale - app/srs.py
- [[calculate_fuzz]] - code - app/srs.py
- [[calculate_sm2]] - code - app/srs.py
- [[detect_leech]] - code - app/srs.py
- [[estimate_retrievability]] - code - app/srs.py
- [[prevent_ease_hell]] - code - app/srs.py
- [[update_srs_review]] - code - app/database.py
- [[Đánh giá và cập nhật trạng thái thẻ FSRS.]] - rationale - app/srs.py
- [[Động cơ tính toán độc lập chuẩn FSRS v5 DSR (Difficulty, Stability,…]] - rationale - app/srs.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/FSRS_v5_Cognitive_Engine
SORT file.name ASC
```

## Connections to other communities
- 7 edges to [[_COMMUNITY_SRS Utilities & Leech Detection]]
- 4 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 1 edge to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 1 edge to [[_COMMUNITY_Multi-Provider AI Gateway]]
- 1 edge to [[_COMMUNITY_Study Review Stats Sync]]

## Top bridge nodes
- [[FSRSEngine]] - degree 16, connects to 2 communities
- [[FSRSRating]] - degree 8, connects to 2 communities
- [[update_srs_review]] - degree 5, connects to 2 communities
- [[dot-evaluate()]] - degree 14, connects to 1 community
- [[Any_3]] - degree 2, connects to 1 community