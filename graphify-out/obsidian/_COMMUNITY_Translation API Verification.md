---
type: community
cohesion: 0.06
members: 45
---

# Translation API Verification

**Cohesion:** 0.06 - loosely connected
**Members:** 45 nodes

## Members
- [[dot-test_api_upload_endpoint_with_txt_and_csv()]] - code - test_vocabmaster_pro.py
- [[dot-test_bulk_inflected_words_lookup()]] - code - test_vocabmaster_pro.py
- [[dot-test_docx_generation_and_vocab_extraction()]] - code - test_vocabmaster_pro.py
- [[dot-test_fetch_thesaurus_function()]] - code - test_vocabmaster_pro.py
- [[dot-test_inflected_words_return_valid_vietnamese()]] - code - test_vocabmaster_pro.py
- [[dot-test_no_word_returns_english_as_vietnamese_meaning()]] - code - test_vocabmaster_pro.py
- [[dot-test_pdf_parsing_hyphenation_and_ligatures()]] - code - test_vocabmaster_pro.py
- [[dot-test_phrase_translation_via_api()]] - code - test_vocabmaster_pro.py
- [[dot-test_single_word_api_endpoint()]] - code - test_vocabmaster_pro.py
- [[dot-test_single_word_offline_lookup()]] - code - test_vocabmaster_pro.py
- [[dot-test_thesaurus_api_endpoint()]] - code - test_vocabmaster_pro.py
- [[dot-test_translate_long_sentence_via_get()]] - code - test_vocabmaster_pro.py
- [[dot-test_translate_smart_post_endpoint()]] - code - test_vocabmaster_pro.py
- [[API GET apitranslate phải dịch mượt mà các cụm từ tiếng Anh sang tiếng Việt.]] - rationale - test_vocabmaster_pro.py
- [[GET apithesaurusword=perseverance phải trả về HTTP 200 và cấu trúc chuẩn.]] - rationale - test_vocabmaster_pro.py
- [[GET apitranslate với câu dài nhiều hơn 5 từ.]] - rationale - test_vocabmaster_pro.py
- [[Helper gọi API apitranslate linh hoạt hỗ trợ cả param 'word' và 'text'.]] - rationale - test_vocabmaster_pro.py
- [[Hàm fetch_thesaurus phải trả về danh sách từ đồngtrái nghĩa có nghĩa tiếng…]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử API POST apiupload với file TXT và CSV.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử bóc tách từ vựng từ PDF, DOCX, TXT và CSV.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử cơ chế nhận diện gốc từ và dịch các biến thể ngữ pháp phức tạp.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử dịch câu dài và bóc tách từ vựng trọng tâm từ câu.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử dịch cụm từ, thành ngữ và kết hợp từ (Collocations).]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử endpoint GET apitranslate với từ đơn.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử tra cứu và dịch các từ vựng tiếng Anh đơn lẻ.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm thử tính năng tra từ đồng nghĩa & trái nghĩa có giải thích nghĩa tiếng…]] - rationale - test_vocabmaster_pro.py
- [[Kiểm tra chuỗi có chứa ký tự tiếng Việt có dấu hay không.]] - rationale - test_vocabmaster_pro.py
- [[Kiểm tra tra cứu hàng loạt (bulk lookup) các từ biến thể qua…]] - rationale - test_vocabmaster_pro.py
- [[Kiểm tra xử lý nối từ bị gãy dòng (hy-phen) và ligatures trong PDF.]] - rationale - test_vocabmaster_pro.py
- [[Nghĩa tiếng Việt không bao giờ được phép trùng lặp nguyên bản với từ tiếng Anh.]] - rationale - test_vocabmaster_pro.py
- [[POST apitranslate-smart (nếu có) hoặc fallback qua translate logic.]] - rationale - test_vocabmaster_pro.py
- [[Quy tắc tuyệt đối Toàn bộ từ vựng đầu ra phải có nghĩa tiếng Việt hợp lệ.]] - rationale - test_vocabmaster_pro.py
- [[TestFileUploadAndBulkExtraction]] - code - test_vocabmaster_pro.py
- [[TestInflectionsAndLemmatization]] - code - test_vocabmaster_pro.py
- [[TestNoUntranslatedFallbackRule]] - code - test_vocabmaster_pro.py
- [[TestPhrasesAndCollocations]] - code - test_vocabmaster_pro.py
- [[TestSingleWordTranslation]] - code - test_vocabmaster_pro.py
- [[TestSmartContextualTranslation]] - code - test_vocabmaster_pro.py
- [[TestThesaurusAndNuances]] - code - test_vocabmaster_pro.py
- [[Tạo file DOCX mẫu trong bộ nhớ và kiểm tra bóc tách từ vựng.]] - rationale - test_vocabmaster_pro.py
- [[Từ biến thể BẮT BUỘC phải tra ra nghĩa tiếng Việt chuẩn, không được rỗng hoặc…]] - rationale - test_vocabmaster_pro.py
- [[Từ điển offline 108K phải trả về nghĩa tiếng Việt chính xác và có IPA, POS.]] - rationale - test_vocabmaster_pro.py
- [[call_translate_api()]] - code - test_vocabmaster_pro.py
- [[has_vietnamese_characters()]] - code - test_vocabmaster_pro.py
- [[parametrize_2]] - code

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Translation_API_Verification
SORT file.name ASC
```

## Connections to other communities
- 14 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 4 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 1 edge to [[_COMMUNITY_Smart Translation & Context NLP]]

## Top bridge nodes
- [[has_vietnamese_characters()]] - degree 14, connects to 1 community
- [[call_translate_api()]] - degree 8, connects to 1 community
- [[TestFileUploadAndBulkExtraction]] - degree 6, connects to 1 community
- [[dot-test_inflected_words_return_valid_vietnamese()]] - degree 6, connects to 1 community
- [[dot-test_no_word_returns_english_as_vietnamese_meaning()]] - degree 6, connects to 1 community