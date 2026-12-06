---
source_file: "test_e2e_vocabmaster.py"
type: "code"
community: "E2E Study Lifecycle Tests"
location: "L64"
tags:
  - graphify/code
  - graphify/EXTRACTED
  - community/E2E_Study_Lifecycle_Tests
---

# .add_word()

## Connections
- [[dot-test_t1_02_flashcard_new_word_appears()]] - `calls` [EXTRACTED]
- [[dot-test_t1_03_flashcard_review_good()]] - `calls` [EXTRACTED]
- [[dot-test_t1_04_flashcard_review_fail()]] - `calls` [EXTRACTED]
- [[dot-test_t1_05_flashcard_review_logs_created()]] - `calls` [EXTRACTED]
- [[dot-test_t1_06_flashcard_metadata_returned()]] - `calls` [EXTRACTED]
- [[dot-test_t1_17_quiz_review_submission_mode()]] - `calls` [EXTRACTED]
- [[dot-test_t1_18_quiz_stored_distractors_json()]] - `calls` [EXTRACTED]
- [[dot-test_t1_23_cloze_review_submission_mode()]] - `calls` [EXTRACTED]
- [[dot-test_t1_28_match_review_submission_mode()]] - `calls` [EXTRACTED]
- [[dot-test_t1_34_thesaurus_saved_status_indicator()]] - `calls` [EXTRACTED]
- [[dot-test_t1_41_xss_in_word_creation()]] - `calls` [EXTRACTED]
- [[dot-test_t1_42_xss_in_meaning()]] - `calls` [EXTRACTED]
- [[dot-test_t1_43_sql_injection_search_resilience()]] - `calls` [EXTRACTED]
- [[dot-test_t1_47_pagination_limit_and_offset()]] - `calls` [EXTRACTED]
- [[dot-test_t1_48_pagination_offset_progression()]] - `calls` [EXTRACTED]
- [[dot-test_t1_51_stats_single_query_aggregation()]] - `calls` [EXTRACTED]
- [[dot-test_t2_19_word_with_leading_trailing_whitespace_stripped()]] - `calls` [EXTRACTED]
- [[dot-test_t2_20_hyphenated_word()]] - `calls` [EXTRACTED]
- [[dot-test_t2_45_offset_beyond_total()]] - `calls` [EXTRACTED]
- [[dot-test_t2_46_limit_zero()]] - `calls` [EXTRACTED]
- [[dot-test_t2_47_search_literal_percent()]] - `calls` [EXTRACTED]
- [[dot-test_t2_48_search_literal_underscore()]] - `calls` [EXTRACTED]
- [[dot-test_t2_50_upsert_existing_word()]] - `calls` [EXTRACTED]
- [[dot-test_t3_02_five_round_mastery_progression()]] - `calls` [EXTRACTED]
- [[dot-test_t3_03_mastered_word_relapses_on_failure()]] - `calls` [EXTRACTED]
- [[dot-test_t3_04_thesaurus_save_and_recheck_status()]] - `calls` [EXTRACTED]
- [[dot-test_t3_05_quiz_from_saved_word()]] - `calls` [EXTRACTED]
- [[dot-test_t3_06_match_game_full_flow()]] - `calls` [EXTRACTED]
- [[dot-test_t3_09_clear_all_words_cascades_reviews()]] - `calls` [EXTRACTED]
- [[dot-test_t3_10_multi_mode_review_history()]] - `calls` [EXTRACTED]
- [[dot-test_t3_11_stats_synchronization_lifecycle()]] - `calls` [EXTRACTED]
- [[dot-test_t3_12_combined_status_and_search_query()]] - `calls` [EXTRACTED]
- [[dot-test_t4_01_student_onboarding_journey()]] - `calls` [EXTRACTED]
- [[dot-test_t4_02_academic_passage_reading_and_word_saving()]] - `calls` [EXTRACTED]
- [[dot-test_t4_03_comprehensive_exam_session()]] - `calls` [EXTRACTED]
- [[dot-test_t4_04_speed_matching_game_challenge()]] - `calls` [EXTRACTED]
- [[dot-test_t4_05_spaced_repetition_multi_stage_mastery()]] - `calls` [EXTRACTED]
- [[dot-test_t4_06_relapse_and_recovery_journey()]] - `calls` [EXTRACTED]
- [[BaseVocabMasterTest]] - `method` [EXTRACTED]

#graphify/code #graphify/EXTRACTED #community/E2E_Study_Lifecycle_Tests