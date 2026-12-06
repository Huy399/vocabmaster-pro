---
type: community
cohesion: 0.14
members: 14
---

# Real-World E2E User Journeys

**Cohesion:** 0.14 - loosely connected
**Members:** 14 nodes

## Members
- [[dot-test_t4_01_student_onboarding_journey()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t4_02_academic_passage_reading_and_word_saving()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t4_03_comprehensive_exam_session()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t4_04_speed_matching_game_challenge()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t4_05_spaced_repetition_multi_stage_mastery()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t4_06_relapse_and_recovery_journey()]] - code - test_e2e_vocabmaster.py
- [[A new student starts from 0, adds 3 target vocabulary items, studies card 1.]] - rationale - test_e2e_vocabmaster.py
- [[Simulates spaced learning over multiple review milestones to complete mastery.]] - rationale - test_e2e_vocabmaster.py
- [[Student finishes matching game with 6 word pairs cleanly.]] - rationale - test_e2e_vocabmaster.py
- [[Student masters word, forgets it after vacation, relearns it.]] - rationale - test_e2e_vocabmaster.py
- [[Student runs a 5-question exam (3 quiz + 2 cloze questions) scoring 45.]] - rationale - test_e2e_vocabmaster.py
- [[Student uploads reading material, inspects reader, looks up thesaurus, saves…]] - rationale - test_e2e_vocabmaster.py
- [[TestTier4RealWorldScenarios]] - code - test_e2e_vocabmaster.py
- [[Tier 4 Comprehensive end-to-end user workflows and student journeys.]] - rationale - test_e2e_vocabmaster.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Real-World_E2E_User_Journeys
SORT file.name ASC
```

## Connections to other communities
- 6 edges to [[_COMMUNITY_E2E Study Lifecycle Tests]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_E2E Isolated Test Fixture]]

## Top bridge nodes
- [[TestTier4RealWorldScenarios]] - degree 9, connects to 2 communities
- [[dot-test_t4_01_student_onboarding_journey()]] - degree 3, connects to 1 community
- [[dot-test_t4_02_academic_passage_reading_and_word_saving()]] - degree 3, connects to 1 community
- [[dot-test_t4_03_comprehensive_exam_session()]] - degree 3, connects to 1 community
- [[dot-test_t4_04_speed_matching_game_challenge()]] - degree 3, connects to 1 community