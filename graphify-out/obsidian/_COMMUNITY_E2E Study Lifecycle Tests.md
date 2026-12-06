---
type: community
cohesion: 0.06
members: 38
---

# E2E Study Lifecycle Tests

**Cohesion:** 0.06 - loosely connected
**Members:** 38 nodes

## Members
- [[dot-add_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_02_flashcard_new_word_appears()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_03_flashcard_review_good()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_04_flashcard_review_fail()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_05_flashcard_review_logs_created()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_06_flashcard_metadata_returned()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_17_quiz_review_submission_mode()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_18_quiz_stored_distractors_json()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_23_cloze_review_submission_mode()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_28_match_review_submission_mode()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_34_thesaurus_saved_status_indicator()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_41_xss_in_word_creation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_42_xss_in_meaning()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_43_sql_injection_search_resilience()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_47_pagination_limit_and_offset()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_48_pagination_offset_progression()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_51_stats_single_query_aggregation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_19_word_with_leading_trailing_whitespace_stripped()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_20_hyphenated_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_45_offset_beyond_total()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_46_limit_zero()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_47_search_literal_percent()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_48_search_literal_underscore()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_50_upsert_existing_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_01_upload_to_words_lifecycle()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_02_five_round_mastery_progression()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_03_mastered_word_relapses_on_failure()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_04_thesaurus_save_and_recheck_status()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_05_quiz_from_saved_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_06_match_game_full_flow()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_07_document_deletion_preserves_words()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_08_clear_all_documents_preserves_words()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_09_clear_all_words_cascades_reviews()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_10_multi_mode_review_history()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_11_stats_synchronization_lifecycle()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t3_12_combined_status_and_search_query()]] - code - test_e2e_vocabmaster.py
- [[TestTier3CrossFeatureCombinations]] - code - test_e2e_vocabmaster.py
- [[Tier 3 Multi-feature workflows, cascading updates, and data lifecycles.]] - rationale - test_e2e_vocabmaster.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/E2E_Study_Lifecycle_Tests
SORT file.name ASC
```

## Connections to other communities
- 16 edges to [[_COMMUNITY_Cloze & Feature E2E Tests]]
- 7 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 6 edges to [[_COMMUNITY_Real-World E2E User Journeys]]
- 2 edges to [[_COMMUNITY_E2E Isolated Test Fixture]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[dot-add_word()]] - degree 39, connects to 2 communities
- [[TestTier3CrossFeatureCombinations]] - degree 15, connects to 2 communities
- [[dot-test_t1_02_flashcard_new_word_appears()]] - degree 2, connects to 1 community
- [[dot-test_t1_03_flashcard_review_good()]] - degree 2, connects to 1 community
- [[dot-test_t1_04_flashcard_review_fail()]] - degree 2, connects to 1 community