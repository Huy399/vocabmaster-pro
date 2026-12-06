---
type: community
cohesion: 0.15
members: 13
---

# Smart Distractor Generator

**Cohesion:** 0.15 - loosely connected
**Members:** 13 nodes

## Members
- [[dot-test_t1_13_quiz_distractors_count()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_14_quiz_distractors_differ_from_target()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_15_quiz_distractors_exclude_target_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_16_quiz_distractor_capitalization()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_39_distractors_count_1()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_40_distractors_count_5()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_41_distractor_split_slash()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_42_distractor_split_comma()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_43_distractor_unknown_pos()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_44_distractor_empty_meaning()]] - code - test_e2e_vocabmaster.py
- [[Sinh các phương án gây nhiễu cùng loại từ siêu tốc O(1) chuẩn ngữ nghĩa tiếng…]] - rationale - app/vocab_engine.py
- [[generate_smart_distractors()]] - code - app/vocab_engine.py
- [[is_valid_distractor()]] - code - app/vocab_engine.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Smart_Distractor_Generator
SORT file.name ASC
```

## Connections to other communities
- 6 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 6 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 4 edges to [[_COMMUNITY_Cloze & Feature E2E Tests]]
- 2 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_FastAPI REST Endpoints]]
- 1 edge to [[_COMMUNITY_Pydantic API Payloads]]
- 1 edge to [[_COMMUNITY_SRS Boundary Stress Tests]]

## Top bridge nodes
- [[generate_smart_distractors()]] - degree 23, connects to 5 communities
- [[dot-test_t1_13_quiz_distractors_count()]] - degree 2, connects to 1 community
- [[dot-test_t1_14_quiz_distractors_differ_from_target()]] - degree 2, connects to 1 community
- [[dot-test_t1_15_quiz_distractors_exclude_target_word()]] - degree 2, connects to 1 community
- [[dot-test_t1_16_quiz_distractor_capitalization()]] - degree 2, connects to 1 community