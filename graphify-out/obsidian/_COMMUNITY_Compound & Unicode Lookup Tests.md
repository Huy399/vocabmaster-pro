---
type: community
cohesion: 0.08
members: 29
---

# Compound & Unicode Lookup Tests

**Cohesion:** 0.08 - loosely connected
**Members:** 29 nodes

## Members
- [[dot-test_compound_words_hyphenated()]] - code - test_edge_stress.py
- [[dot-test_compound_words_open_phrases()]] - code - test_edge_stress.py
- [[dot-test_diacritics_and_vietnamese_rejection_in_thesaurus()]] - code - test_edge_stress.py
- [[dot-test_empty_and_whitespace_inputs()]] - code - test_edge_stress.py
- [[dot-test_extremely_long_inputs_boundary()]] - code - test_edge_stress.py
- [[dot-test_injection_payload_sanitization()]] - code - test_edge_stress.py
- [[dot-test_mixed_case_handling()]] - code - test_edge_stress.py
- [[dot-test_polysemous_words_primary_pos_and_lookup()]] - code - test_edge_stress.py
- [[dot-test_polysemy_blocked_rules()]] - code - test_edge_stress.py
- [[dot-test_reader_punctuation_trimming()]] - code - test_edge_stress.py
- [[dot-test_special_characters_contractions()]] - code - test_edge_stress.py
- [[dot-test_thesaurus_context_disambiguation()]] - code - test_edge_stress.py
- [[dot-test_unicode_smart_quotes_and_dashes_normalized()]] - code - test_edge_stress.py
- [[API dịch nhanh cho Reader phải tự bóc tách dấu câu thừa quanh từ vựng.]] - rationale - test_edge_stress.py
- [[Các chuỗi SQL Injection và XSS trong ô tìm kiếm phải bị chặn an toàn.]] - rationale - test_edge_stress.py
- [[Các liên kết nghĩa saithô tục của từ đa nghĩa phải bị loại bỏ hoàn toàn.]] - rationale - test_edge_stress.py
- [[Các từ viết hoathường lẫn lộn phải được chuyển về chữ thường chuẩn xác.]] - rationale - test_edge_stress.py
- [[Dấu nháy đơn cong unicode (’ ‘) và gạch nối enem-dash (– —) phải được tự động…]] - rationale - test_edge_stress.py
- [[Hệ thống phải hỗ trợ các cụm từ ghép có khoảng trắng (open compounds).]] - rationale - test_edge_stress.py
- [[Hệ thống phải hỗ trợ từ viết tắt có dấu nháy đơn chuẩn ASCII.]] - rationale - test_edge_stress.py
- [[Hệ thống phải tra cứu trơn tru các từ ghép có dấu gạch ngang (hyphenated).]] - rationale - test_edge_stress.py
- [[Kiểm thử các từ đa nghĩa phức tạp, từ ghép, ký tự đặc biệt, đầu vào cực hạn.]] - rationale - test_edge_stress.py
- [[TestComplexWordsAndEdgeInputs]] - code - test_edge_stress.py
- [[Tra cứu từ đa nghĩa kèm ngữ cảnh câu cụ thể để định hướng nghĩa.]] - rationale - test_edge_stress.py
- [[Từ tra cứu chứa ký tự tiếng Việt có dấu phải bị từ chối với mã lỗi 400 thân…]] - rationale - test_edge_stress.py
- [[Từ đa nghĩa phải được gán đúng loại từ trọng tâm và tra cứu thành công.]] - rationale - test_edge_stress.py
- [[parametrize_1]] - code
- [[Đầu vào cực dài (80 ký tự trong thesaurus, 100 ký tự trong add word) phải…]] - rationale - test_edge_stress.py
- [[Đầu vào trống hoặc toàn khoảng trắng phải trả về lỗi thân thiện (0 crash, 0…]] - rationale - test_edge_stress.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Compound__Unicode_Lookup_Tests
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_Smart Translation & Context NLP]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_SRS Boundary Stress Tests]]

## Top bridge nodes
- [[TestComplexWordsAndEdgeInputs]] - degree 15, connects to 1 community
- [[parametrize_1]] - degree 8, connects to 1 community
- [[dot-test_polysemy_blocked_rules()]] - degree 3, connects to 1 community