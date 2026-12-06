---
source_file: "test_e2e_vocabmaster.py"
type: "code"
community: "SM-2 Algorithm & Tests"
location: "L520"
tags:
  - graphify/code
  - graphify/EXTRACTED
  - community/SM-2_Algorithm__Tests
---

# TestTier2BoundaryCornerCases

## Connections
- [[dot-test_t2_01_rating_0_blackout()]] - `method` [EXTRACTED]
- [[dot-test_t2_02_rating_1_failure()]] - `method` [EXTRACTED]
- [[dot-test_t2_03_rating_2_borderline_fail()]] - `method` [EXTRACTED]
- [[dot-test_t2_04_rating_3_hard_pass()]] - `method` [EXTRACTED]
- [[dot-test_t2_05_rating_4_good_pass()]] - `method` [EXTRACTED]
- [[dot-test_t2_06_rating_5_easy_pass()]] - `method` [EXTRACTED]
- [[dot-test_t2_07_rating_6_clamped_to_5()]] - `method` [EXTRACTED]
- [[dot-test_t2_08_rating_negative_clamped_to_0()]] - `method` [EXTRACTED]
- [[dot-test_t2_09_rating_float_coerced()]] - `method` [EXTRACTED]
- [[dot-test_t2_10_rating_string_coerced()]] - `method` [EXTRACTED]
- [[dot-test_t2_11_ease_factor_minimum_bound()]] - `method` [EXTRACTED]
- [[dot-test_t2_12_ease_factor_maximum_bound()]] - `method` [EXTRACTED]
- [[dot-test_t2_13_interval_maximum_capped_at_365()]] - `method` [EXTRACTED]
- [[dot-test_t2_14_zero_repetitions_gives_interval_1()]] - `method` [EXTRACTED]
- [[dot-test_t2_15_one_repetition_gives_interval_6()]] - `method` [EXTRACTED]
- [[dot-test_t2_16_due_date_utc_midnight_normalization()]] - `method` [EXTRACTED]
- [[dot-test_t2_17_empty_word_creation()]] - `method` [EXTRACTED]
- [[dot-test_t2_18_whitespace_word_validation()]] - `method` [EXTRACTED]
- [[dot-test_t2_19_word_with_leading_trailing_whitespace_stripped()]] - `method` [EXTRACTED]
- [[dot-test_t2_20_hyphenated_word()]] - `method` [EXTRACTED]
- [[dot-test_t2_21_thesaurus_word_with_apostrophe()]] - `method` [EXTRACTED]
- [[dot-test_t2_22_thesaurus_word_exceeding_80_chars_rejected()]] - `method` [EXTRACTED]
- [[dot-test_t2_23_thesaurus_vietnamese_accented_input_rejected()]] - `method` [EXTRACTED]
- [[dot-test_t2_24_thesaurus_malicious_delimiters_rejected()]] - `method` [EXTRACTED]
- [[dot-test_t2_25_translate_empty_string()]] - `method` [EXTRACTED]
- [[dot-test_t2_26_translate_whitespace_only()]] - `method` [EXTRACTED]
- [[dot-test_t2_27_translate_single_char()]] - `method` [EXTRACTED]
- [[dot-test_t2_28_translate_uppercase()]] - `method` [EXTRACTED]
- [[dot-test_t2_29_translate_builtin_vocab()]] - `method` [EXTRACTED]
- [[dot-test_t2_30_translate_uncommon_word()]] - `method` [EXTRACTED]
- [[dot-test_t2_31_upload_zero_bytes_rejected()]] - `method` [EXTRACTED]
- [[dot-test_t2_32_upload_under_20_chars_rejected()]] - `method` [EXTRACTED]
- [[dot-test_t2_33_upload_exact_20_chars_accepted()]] - `method` [EXTRACTED]
- [[dot-test_t2_34_upload_disallowed_extension()]] - `method` [EXTRACTED]
- [[dot-test_t2_35_upload_fake_pdf_header()]] - `method` [EXTRACTED]
- [[dot-test_t2_36_upload_fake_docx_header()]] - `method` [EXTRACTED]
- [[dot-test_t2_37_upload_null_bytes_in_txt()]] - `method` [EXTRACTED]
- [[dot-test_t2_38_upload_unicode_emojis_accepted()]] - `method` [EXTRACTED]
- [[dot-test_t2_39_distractors_count_1()]] - `method` [EXTRACTED]
- [[dot-test_t2_40_distractors_count_5()]] - `method` [EXTRACTED]
- [[dot-test_t2_41_distractor_split_slash()]] - `method` [EXTRACTED]
- [[dot-test_t2_42_distractor_split_comma()]] - `method` [EXTRACTED]
- [[dot-test_t2_43_distractor_unknown_pos()]] - `method` [EXTRACTED]
- [[dot-test_t2_44_distractor_empty_meaning()]] - `method` [EXTRACTED]
- [[dot-test_t2_45_offset_beyond_total()]] - `method` [EXTRACTED]
- [[dot-test_t2_46_limit_zero()]] - `method` [EXTRACTED]
- [[dot-test_t2_47_search_literal_percent()]] - `method` [EXTRACTED]
- [[dot-test_t2_48_search_literal_underscore()]] - `method` [EXTRACTED]
- [[dot-test_t2_49_deduplication_in_batch()]] - `method` [EXTRACTED]
- [[dot-test_t2_50_upsert_existing_word()]] - `method` [EXTRACTED]
- [[dot-test_t2_51_cloze_trailing_punctuation()]] - `method` [EXTRACTED]
- [[dot-test_t2_52_cloze_empty_answer_fails()]] - `method` [EXTRACTED]
- [[dot-test_t2_53_cloze_word_at_start_masked()]] - `method` [EXTRACTED]
- [[dot-test_t2_54_cloze_word_at_end_masked()]] - `method` [EXTRACTED]
- [[dot-test_t2_55_match_small_pool_2_words()]] - `method` [EXTRACTED]
- [[dot-test_t2_56_match_distinct_card_ids()]] - `method` [EXTRACTED]
- [[BaseVocabMasterTest]] - `inherits` [EXTRACTED]
- [[Tier 2 Boundary, corner, and edge cases across algorithms and inputs.]] - `rationale_for` [EXTRACTED]
- [[test_e2e_vocabmaster.py]] - `contains` [EXTRACTED]

#graphify/code #graphify/EXTRACTED #community/SM-2_Algorithm__Tests