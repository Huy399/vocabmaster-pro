---
type: community
cohesion: 0.07
members: 61
---

# Document Upload & Parsers

**Cohesion:** 0.07 - loosely connected
**Members:** 61 nodes

## Members
- [[dot-test_csv_file_extraction()]] - code - test_vocabmaster_pro.py
- [[unnamed]] - rationale - test_vocabmaster_pro.py
- [[Automated Verification Suite for VocabMaster. Tests file parsing (PDF, DOCX),…]] - rationale - test_app.py
- [[Chuẩn hóa toàn bộ chuỗi về Unicode NFC chuẩn quốc tế, xử lý ligatures và loại…]] - rationale - app/parsers.py
- [[Comprehensive Edge & Stress Test Suite for VocabMaster. Tests complex…]] - rationale - test_edge_stress.py
- [[Comprehensive Opaque-Box E2E Test Suite for VocabMaster. Covers = 115 test…]] - rationale - test_e2e_vocabmaster.py
- [[File parsers for PDF, DOCX, TXT and CSV documents with text extraction and…]] - rationale - app/parsers.py
- [[Hàm chạy test độc lập khi thực thi trực tiếp bằng lệnh python.]] - rationale - test_vocabmaster_pro.py
- [[Hàm tổng hợp trích xuất từ vựng - Nếu max_words = 0 Trích xuất TOÀN BỘ tất…]] - rationale - app/vocab_engine.py
- [[Kiểm tra đọc và bóc tách từ vựng từ tệp CSV.]] - rationale - test_vocabmaster_pro.py
- [[Làm sạch văn bản, nối từ bị ngắt dòng (unhyphenate), loại bỏ headerfooter rác,…]] - rationale - app/parsers.py
- [[Sửa lỗi nối từ tiếng Anh bị ngắt dòng bởi dấu gạch nối trong PDF hoặc văn bản…]] - rationale - app/parsers.py
- [[Trích xuất văn bản từ DOCX bảo toàn thứ tự xuất hiện giữa đoạn văn và bảng biểu…]] - rationale - app/parsers.py
- [[Trích xuất văn bản từ nội dung nhị phân của file CSV - Tự động nhận diện bảng…]] - rationale - app/parsers.py
- [[Trích xuất văn bản từ nội dung nhị phân của file PDF bằng PyMuPDF hoặc pypdf…]] - rationale - app/parsers.py
- [[Tách văn bản thành danh sách các câu tiếng Anh hoàn chỉnh, mạch lạc và sạch sẽ…]] - rationale - app/parsers.py
- [[Tự động nhận diện bảng mã UTF-16 BOM, UTF-8-SIG, UTF-8, UTF-16, Windows-1258,…]] - rationale - app/parsers.py
- [[_replace_hyphen()]] - code - app/parsers.py
- [[_sync_process_upload()]] - code - app/main.py
- [[ast]] - concept
- [[clean_text()]] - code - app/parsers.py
- [[csv]] - concept
- [[docx]] - concept
- [[docx_oxml]] - concept
- [[docx_oxml_ns]] - concept
- [[extract_text_from_csv()]] - code - app/parsers.py
- [[extract_text_from_docx()]] - code - app/parsers.py
- [[extract_text_from_pdf()]] - code - app/parsers.py
- [[extract_text_from_txt()]] - code - app/parsers.py
- [[fastapi_testclient]] - concept
- [[io]] - concept
- [[logging]] - concept
- [[mask_url()]] - code - app/parsers.py
- [[normalize_unicode()]] - code - app/parsers.py
- [[os]] - concept
- [[parsers.py]] - code - app/parsers.py
- [[process_document_vocabulary()]] - code - app/vocab_engine.py
- [[pymupdf]] - concept
- [[pypdf]] - concept
- [[pytest]] - concept
- [[requests]] - concept
- [[run_all_tests_standalone()]] - code - test_vocabmaster_pro.py
- [[save_document()]] - code - app/database.py
- [[sentence_quality_score()]] - code - app/parsers.py
- [[split_into_sentences()]] - code - app/parsers.py
- [[tempfile]] - concept
- [[test_app.py]] - code - test_app.py
- [[test_docx_parsing()]] - code - test_app.py
- [[test_e2e_vocabmaster.py]] - code - test_e2e_vocabmaster.py
- [[test_edge_stress.py]] - code - test_edge_stress.py
- [[test_pdf_parsing_and_vocab_extraction()]] - code - test_app.py
- [[test_security_redteam.py]] - code - test_security_redteam.py
- [[test_security_redteam.py — Automated Red Team Security & Robustness Deep Audit…]] - rationale - test_security_redteam.py
- [[test_thesaurus_engine()]] - code - test_app.py
- [[test_vocabmaster_pro.py]] - code - test_vocabmaster_pro.py
- [[time]] - concept
- [[typing]] - concept
- [[unhyphenate_text()]] - code - app/parsers.py
- [[unicodedata]] - concept
- [[upload_document()]] - code - app/main.py
- [[zipfile]] - concept

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Document_Upload__Parsers
SORT file.name ASC
```

## Connections to other communities
- 35 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 23 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 20 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 16 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 14 edges to [[_COMMUNITY_Translation API Verification]]
- 10 edges to [[_COMMUNITY_DOCX & PDF Stress Tests]]
- 9 edges to [[_COMMUNITY_AI Provider Error & Discovery]]
- 9 edges to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 9 edges to [[_COMMUNITY_Lexical Benchmark Runner]]
- 6 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 5 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 4 edges to [[_COMMUNITY_SRS Utilities & Leech Detection]]
- 2 edges to [[_COMMUNITY_Bulk Delete & DB Clearing]]
- 2 edges to [[_COMMUNITY_E2E Isolated Test Fixture]]
- 2 edges to [[_COMMUNITY_Cloze & Feature E2E Tests]]
- 2 edges to [[_COMMUNITY_Smart Distractor Generator]]
- 2 edges to [[_COMMUNITY_Offline Fallback Resilience Tests]]
- 1 edge to [[_COMMUNITY_Provider & Model Normalization]]
- 1 edge to [[_COMMUNITY_Input Sanitization & Translate]]
- 1 edge to [[_COMMUNITY_Pydantic API Payloads]]
- 1 edge to [[_COMMUNITY_Thread-Safe LRU Cache]]
- 1 edge to [[_COMMUNITY_Chunked AI Vocab Extraction]]
- 1 edge to [[_COMMUNITY_E2E Study Lifecycle Tests]]
- 1 edge to [[_COMMUNITY_Real-World E2E User Journeys]]
- 1 edge to [[_COMMUNITY_Compound & Unicode Lookup Tests]]
- 1 edge to [[_COMMUNITY_SRS Boundary Stress Tests]]
- 1 edge to [[_COMMUNITY_SQL Injection Security Tests]]
- 1 edge to [[_COMMUNITY_XSS & Sanitization Security Tests]]
- 1 edge to [[_COMMUNITY_Secret Hygiene & Traversal Tests]]

## Top bridge nodes
- [[test_edge_stress.py]] - degree 52, connects to 16 communities
- [[test_e2e_vocabmaster.py]] - degree 31, connects to 12 communities
- [[test_security_redteam.py]] - degree 16, connects to 8 communities
- [[os]] - degree 13, connects to 8 communities
- [[typing]] - degree 10, connects to 8 communities