---
type: community
cohesion: 0.17
members: 12
---

# SRS Boundary Stress Tests

**Cohesion:** 0.17 - loosely connected
**Members:** 12 nodes

## Members
- [[dot-test_distractor_generation_extreme_inputs()]] - code - test_edge_stress.py
- [[dot-test_review_endpoint_stress()]] - code - test_edge_stress.py
- [[dot-test_sm2_algorithm_calculations()]] - code - test_edge_stress.py
- [[dot-test_sm2_boundary_and_invalid_inputs()]] - code - test_edge_stress.py
- [[dot-test_sm2_repetition_chain_stress()]] - code - test_edge_stress.py
- [[Chạy chuỗi 25 lần ôn tập đúng liên tiếp để kiểm tra ổn định lâu dài.]] - rationale - test_edge_stress.py
- [[Kiểm thử giá trị biên cực hạn của SM-2 (chặn âm, chặn tràn 365 ngày).]] - rationale - test_edge_stress.py
- [[Kiểm thử thuật toán SuperMemo-2 (SM-2), sinh câu hỏi trắc nghiệm và giới hạn…]] - rationale - test_edge_stress.py
- [[Kiểm tra tính toán chuẩn thuật toán SM-2 theo các mức đánh giá nhớ từ (0-5).]] - rationale - test_edge_stress.py
- [[Lưu từ mới và thực hiện ôn tập nhiều lượt liên tiếp qua API.]] - rationale - test_edge_stress.py
- [[Sinh phương án gây nhiễu cho các từ vựng có cấu trúc bất thường (0 crash).]] - rationale - test_edge_stress.py
- [[TestStudyModesAndSRSStress]] - code - test_edge_stress.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/SRS_Boundary_Stress_Tests
SORT file.name ASC
```

## Connections to other communities
- 3 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 2 edges to [[_COMMUNITY_Thread-Safe LRU Cache]]
- 1 edge to [[_COMMUNITY_Smart Distractor Generator]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_Compound & Unicode Lookup Tests]]

## Top bridge nodes
- [[TestStudyModesAndSRSStress]] - degree 9, connects to 2 communities
- [[dot-test_sm2_algorithm_calculations()]] - degree 4, connects to 2 communities
- [[dot-test_distractor_generation_extreme_inputs()]] - degree 3, connects to 1 community
- [[dot-test_sm2_boundary_and_invalid_inputs()]] - degree 3, connects to 1 community
- [[dot-test_sm2_repetition_chain_stress()]] - degree 3, connects to 1 community