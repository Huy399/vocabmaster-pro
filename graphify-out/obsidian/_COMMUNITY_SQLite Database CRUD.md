---
type: community
cohesion: 0.12
members: 32
---

# SQLite Database CRUD

**Cohesion:** 0.12 - loosely connected
**Members:** 32 nodes

## Members
- [[dot-test_t2_49_deduplication_in_batch()]] - code - test_e2e_vocabmaster.py
- [[Any_1]] - code
- [[Chuyển đổi SQLite row thành dict chuẩn hóa kèm distractors và cờ is_leech.]] - rationale - app/database.py
- [[Chuẩn hóa điểm đánh giá SM-2 về khoảng nguyên 0, 5.]] - rationale - app/database.py
- [[Context manager an toàn cho kết nối và transaction SQLite - Tự động đóng kết…]] - rationale - app/database.py
- [[Cập nhật trạng thái nhớ từ sau một lượt ôn tập giữ SM-2 tương thích ngược và…]] - rationale - app/database.py
- [[Database management with SQLite for Vocabulary Learning Application.]] - rationale - app/database.py
- [[Giải mã JSON danh sách an toàn, chống crash khi dữ liệu null hoặc malformed.]] - rationale - app/database.py
- [[Kiểm tra nhanh trạng thái lưu của danh sách từ O(N) mà không cần nạp toàn bộ DB.]] - rationale - app/database.py
- [[Lấy danh sách các từ đã đến hạn ôn tập theo thuật toán SRS.]] - rationale - app/database.py
- [[Row]] - code
- [[Tính số ngày đã trôi qua từ lần ôn trước (0.0 nếu chưa từng ôn hoặc dữ liệu…]] - rationale - app/database.py
- [[_compute_elapsed_days()]] - code - app/database.py
- [[_hydrate_word_row()]] - code - app/database.py
- [[_normalize_quality()]] - code - app/database.py
- [[api_get_words()]] - code - app/main.py
- [[check_words_saved_status()]] - code - app/database.py
- [[contextlib]] - concept
- [[count_words()]] - code - app/database.py
- [[database.py]] - code - app/database.py
- [[datetime]] - code
- [[delete_word_by_id()]] - code - app/database.py
- [[get_all_documents()]] - code - app/database.py
- [[get_all_words()]] - code - app/database.py
- [[get_db_context()]] - code - app/database.py
- [[get_document_by_id()]] - code - app/database.py
- [[get_due_words()]] - code - app/database.py
- [[json]] - concept
- [[safe_json_loads()]] - code - app/database.py
- [[save_words()]] - code - app/database.py
- [[update_srs_review()]] - code - app/database.py
- [[Đếm tổng số từ vựng phù hợp với bộ lọc bằng câu lệnh SQL COUNT() hiệu năng cao.]] - rationale - app/database.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/SQLite_Database_CRUD
SORT file.name ASC
```

## Connections to other communities
- 23 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 17 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 12 edges to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 8 edges to [[_COMMUNITY_SRS Utilities & Leech Detection]]
- 7 edges to [[_COMMUNITY_Bulk Delete & DB Clearing]]
- 4 edges to [[_COMMUNITY_FSRS v5 Cognitive Engine]]
- 4 edges to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 3 edges to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 3 edges to [[_COMMUNITY_SQL Injection Security Tests]]
- 2 edges to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 2 edges to [[_COMMUNITY_Pydantic API Payloads]]
- 2 edges to [[_COMMUNITY_Lexical Benchmark Runner]]
- 1 edge to [[_COMMUNITY_AI Provider Error & Discovery]]
- 1 edge to [[_COMMUNITY_XSS & Sanitization Security Tests]]
- 1 edge to [[_COMMUNITY_Smart Translation & Context NLP]]

## Top bridge nodes
- [[database.py]] - degree 44, connects to 9 communities
- [[update_srs_review()]] - degree 16, connects to 7 communities
- [[json]] - degree 13, connects to 6 communities
- [[get_db_context()]] - degree 23, connects to 5 communities
- [[save_words()]] - degree 14, connects to 4 communities