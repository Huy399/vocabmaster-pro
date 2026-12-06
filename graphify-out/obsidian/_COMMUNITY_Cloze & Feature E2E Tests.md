---
type: community
cohesion: 0.07
members: 31
---

# Cloze & Feature E2E Tests

**Cohesion:** 0.07 - loosely connected
**Members:** 31 nodes

## Members
- [[dot-make_docx_bytes()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_01_flashcard_due_words_initial()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_19_cloze_sentence_masking()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_20_cloze_case_insensitive_match()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_21_cloze_whitespace_tolerance()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_22_cloze_incorrect_evaluation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_24_match_card_generation()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_25_match_correct_pair()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_26_match_mismatched_pair()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_27_match_scoring_formula()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_29_thesaurus_lookup_abundant()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_30_thesaurus_drift_sound()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_31_thesaurus_drift_fair()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_32_thesaurus_drift_fine()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_33_thesaurus_drift_lead_patient()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_35_extract_docx_text()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_37_upload_txt_endpoint()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_38_upload_docx_endpoint()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_40_get_document_detail()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_44_path_traversal_upload_filename()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_45_magic_bytes_fake_pdf_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_46_magic_bytes_fake_docx_rejected()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_49_translation_cache_hit()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_50_thesaurus_cache_hit()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_52_post_word_missing_meaning_422()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_53_review_invalid_word_id_400()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_54_get_missing_document_404()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_55_delete_missing_word_404()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_56_error_json_contains_detail()]] - code - test_e2e_vocabmaster.py
- [[TestTier1FeatureCoverage]] - code - test_e2e_vocabmaster.py
- [[Tier 1 Feature Coverage across 10 functional domains.]] - rationale - test_e2e_vocabmaster.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Cloze__Feature_E2E_Tests
SORT file.name ASC
```

## Connections to other communities
- 16 edges to [[_COMMUNITY_E2E Study Lifecycle Tests]]
- 6 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 4 edges to [[_COMMUNITY_E2E Isolated Test Fixture]]
- 4 edges to [[_COMMUNITY_Smart Distractor Generator]]
- 2 edges to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[TestTier1FeatureCoverage]] - degree 59, connects to 5 communities
- [[dot-make_docx_bytes()]] - degree 3, connects to 1 community
- [[dot-test_t1_35_extract_docx_text()]] - degree 3, connects to 1 community