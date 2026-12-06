---
type: community
cohesion: 0.05
members: 53
---

# SM-2 Algorithm & Tests

**Cohesion:** 0.05 - loosely connected
**Members:** 53 nodes

## Members
- [[dot-test_t1_07_sm2_calc_first_good()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_08_sm2_calc_second_good()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_09_sm2_calc_third_good()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_10_sm2_calc_reset_on_failure()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_11_sm2_calc_ease_factor_increase_on_perfect()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_12_sm2_calc_ease_factor_decrease_on_hard()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_01_rating_0_blackout()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_02_rating_1_failure()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_03_rating_2_borderline_fail()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_04_rating_3_hard_pass()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_05_rating_4_good_pass()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_06_rating_5_easy_pass()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_07_rating_6_clamped_to_5()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_08_rating_negative_clamped_to_0()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_09_rating_float_coerced()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_10_rating_string_coerced()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_11_ease_factor_minimum_bound()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_12_ease_factor_maximum_bound()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_13_interval_maximum_capped_at_365()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_14_zero_repetitions_gives_interval_1()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_15_one_repetition_gives_interval_6()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_16_due_date_utc_midnight_normalization()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_17_empty_word_creation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_18_whitespace_word_validation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_21_thesaurus_word_with_apostrophe()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_22_thesaurus_word_exceeding_80_chars_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_23_thesaurus_vietnamese_accented_input_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_24_thesaurus_malicious_delimiters_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_25_translate_empty_string()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_26_translate_whitespace_only()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_27_translate_single_char()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_28_translate_uppercase()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_29_translate_builtin_vocab()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_30_translate_uncommon_word()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_31_upload_zero_bytes_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_32_upload_under_20_chars_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_33_upload_exact_20_chars_accepted()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_34_upload_disallowed_extension()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_35_upload_fake_pdf_header()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_36_upload_fake_docx_header()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_37_upload_null_bytes_in_txt()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_38_upload_unicode_emojis_accepted()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_51_cloze_trailing_punctuation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_52_cloze_empty_answer_fails()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_53_cloze_word_at_start_masked()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_54_cloze_word_at_end_masked()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_55_match_small_pool_2_words()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t2_56_match_distinct_card_ids()]] - code - test_e2e_vocabmaster.py
- [[Nâng cấp thuật toán SuperMemo-2 (SM-2) kết hợp hệ số ổn định trí nhớ FSRS. 100%…]] - rationale - app/srs.py
- [[TestTier2BoundaryCornerCases]] - code - test_e2e_vocabmaster.py
- [[Tier 2 Boundary, corner, and edge cases across algorithms and inputs.]] - rationale - test_e2e_vocabmaster.py
- [[calculate_sm2()]] - code - app/srs.py
- [[test_srs_algorithm()]] - code - test_app.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/SM-2_Algorithm__Tests
SORT file.name ASC
```

## Connections to other communities
- 7 edges to [[_COMMUNITY_E2E Study Lifecycle Tests]]
- 6 edges to [[_COMMUNITY_Cloze & Feature E2E Tests]]
- 6 edges to [[_COMMUNITY_Smart Distractor Generator]]
- 5 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 4 edges to [[_COMMUNITY_SRS Utilities & Leech Detection]]
- 3 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 3 edges to [[_COMMUNITY_SRS Boundary Stress Tests]]
- 1 edge to [[_COMMUNITY_Ease-Hell Prevention Guard]]
- 1 edge to [[_COMMUNITY_FSRS v5 Cognitive Engine]]
- 1 edge to [[_COMMUNITY_E2E Isolated Test Fixture]]

## Top bridge nodes
- [[calculate_sm2()]] - degree 38, connects to 6 communities
- [[TestTier2BoundaryCornerCases]] - degree 59, connects to 5 communities
- [[test_srs_algorithm()]] - degree 2, connects to 1 community
- [[dot-test_t1_07_sm2_calc_first_good()]] - degree 2, connects to 1 community
- [[dot-test_t1_08_sm2_calc_second_good()]] - degree 2, connects to 1 community