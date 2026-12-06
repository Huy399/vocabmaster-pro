---
type: community
cohesion: 0.08
members: 24
---

# DOCX & PDF Stress Tests

**Cohesion:** 0.08 - loosely connected
**Members:** 24 nodes

## Members
- [[dot-test_api_upload_docx_and_pdf_stress()]] - code - test_edge_stress.py
- [[dot-test_api_upload_invalid_files()]] - code - test_edge_stress.py
- [[dot-test_docx_complex_table_merged_cells()]] - code - test_edge_stress.py
- [[dot-test_docx_large_document_stress()]] - code - test_edge_stress.py
- [[dot-test_docx_multi_column_table_2col()]] - code - test_edge_stress.py
- [[dot-test_docx_numbered_table_with_pos_and_ipa()]] - code - test_edge_stress.py
- [[dot-test_docx_sparse_and_empty_cells()]] - code - test_edge_stress.py
- [[dot-test_pdf_corrupted_fallback_resilience()]] - code - test_edge_stress.py
- [[dot-test_pdf_large_document_multi_page()]] - code - test_edge_stress.py
- [[dot-test_pdf_with_tables_and_formatting()]] - code - test_edge_stress.py
- [[dot-test_txt_various_encodings()]] - code - test_edge_stress.py
- [[Bóc tách PDF chứa cấu trúc dữ liệu theo cộtbảng.]] - rationale - test_edge_stress.py
- [[Bóc tách bảng 2 cột phổ biến (Word  Meaning) không được bỏ sót bất kỳ từ nào.]] - rationale - test_edge_stress.py
- [[Bóc tách bảng 5 cột có số thứ tự (STT  Word  POS  IPA  Meaning).]] - rationale - test_edge_stress.py
- [[Bảng DOCX có ô trống ở giữa hoặc ô trống ở cuối vẫn không gây lỗi.]] - rationale - test_edge_stress.py
- [[Chịu tải tài liệu DOCX kích thước lớn (250+ đoạn văn, hàng nghìn từ).]] - rationale - test_edge_stress.py
- [[DOCX có cấu trúc bảng phức tạp với ô gộp (horizontal merge  gridSpan).]] - rationale - test_edge_stress.py
- [[Hỗ trợ tự động nhận diện UTF-8, UTF-8-BOM, UTF-16, Windows-1258.]] - rationale - test_edge_stress.py
- [[Kiểm thử chịu tải bộ bóc tách tài liệu DOCX và PDF với bảng biểu phức tạp và…]] - rationale - test_edge_stress.py
- [[PDF bị lỗi cấu trúc hoặc thiếu header phải xử lý an toàn không gây crash 500.]] - rationale - test_edge_stress.py
- [[TestDocumentParsersStress]] - code - test_edge_stress.py
- [[Tạo file PDF thực tế nhiều trang (5 trang) và bóc tách đầy đủ nội dung bằng…]] - rationale - test_edge_stress.py
- [[Upload file giả mạo extension hoặc file rỗng phải trả về 400 Bad Request.]] - rationale - test_edge_stress.py
- [[Upload tài liệu DOCX và PDF thực tế qua endpoint POST apiupload.]] - rationale - test_edge_stress.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/DOCX__PDF_Stress_Tests
SORT file.name ASC
```

## Connections to other communities
- 10 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 5 edges to [[_COMMUNITY_Smart Translation & Context NLP]]

## Top bridge nodes
- [[dot-test_docx_complex_table_merged_cells()]] - degree 4, connects to 2 communities
- [[dot-test_docx_multi_column_table_2col()]] - degree 4, connects to 2 communities
- [[dot-test_docx_numbered_table_with_pos_and_ipa()]] - degree 4, connects to 2 communities
- [[dot-test_docx_sparse_and_empty_cells()]] - degree 4, connects to 2 communities
- [[dot-test_pdf_with_tables_and_formatting()]] - degree 4, connects to 2 communities