---
type: community
cohesion: 0.14
members: 29
---

# 108K Offline Dictionary & GTX

**Cohesion:** 0.14 - loosely connected
**Members:** 29 nodes

## Members
- [[Any_2]] - code
- [[Bóc tách từ loại (POS) và chuẩn hóa nghĩa tiếng Việt, xử lý cả tham chiếu chéo…]] - rationale - app/offline_full_dict.py
- [[Chuẩn hóa dữ liệu thô từ SQLite thành cấu trúc từ vựng chuẩn.]] - rationale - app/offline_full_dict.py
- [[Connection]] - code
- [[Dịch câu, đoạn văn hoặc cụm từ đa tầng Tier 1 Google Translate Android Client…]] - rationale - app/main.py
- [[Làm sạch nghĩa tiếng Việt triệt để, loại bỏ tiền tố rác, ký tự kỹ thuật, thẻ…]] - rationale - app/offline_full_dict.py
- [[Lấy kết nối SQLite chỉ đọc cho thread hiện tại với bộ nhớ đệm RAM tối đa.]] - rationale - app/offline_full_dict.py
- [[Thuật toán sinh danh sách từ ứng viên theo thứ tự ưu tiên (Lemmatization…]] - rationale - app/offline_full_dict.py
- [[Tra cứu cache và SQLite B-Tree, trả về tuple dữ liệu thô.]] - rationale - app/offline_full_dict.py
- [[Tra cứu hàng loạt nhiều từ cùng lúc (O(1) B-Tree Index). Thời gian phản hồi…]] - rationale - app/offline_full_dict.py
- [[Tra cứu siêu tốc từ điển 108.000 từ kết hợp Lemmatization toàn diện. Thời gian…]] - rationale - app/offline_full_dict.py
- [[Trích xuất nghĩa tiếng Việt chuẩn theo đúng từ loại mục tiêu (verb, adjective,…]] - rationale - app/offline_full_dict.py
- [[Trích xuất từ gốc khi mục từ điển là một liên kết tham chiếu Ví dụ 'went' -…]] - rationale - app/offline_full_dict.py
- [[Ultra-fast Offline Full English-Vietnamese Dictionary Engine (108,854 words).…]] - rationale - app/offline_full_dict.py
- [[_cached_lookup()]] - code - app/offline_full_dict.py
- [[_clean_definition()]] - code - app/offline_full_dict.py
- [[_extract_pos_meaning_from_html()]] - code - app/offline_full_dict.py
- [[_parse_row()]] - code - app/offline_full_dict.py
- [[_resolve_reference_target()]] - code - app/offline_full_dict.py
- [[add_cand()]] - code - app/offline_full_dict.py
- [[clean_vietnamese_meaning()]] - code - app/offline_full_dict.py
- [[generate_lemmatized_candidates()]] - code - app/offline_full_dict.py
- [[get_db_connection()]] - code - app/offline_full_dict.py
- [[lookup_full_dict()]] - code - app/offline_full_dict.py
- [[lookup_full_dict_bulk()]] - code - app/offline_full_dict.py
- [[offline_full_dict.py]] - code - app/offline_full_dict.py
- [[re]] - concept
- [[sqlite3]] - concept
- [[translate_text_gtx_single()]] - code - app/main.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/108K_Offline_Dictionary__GTX
SORT file.name ASC
```

## Connections to other communities
- 18 edges to [[_COMMUNITY_Smart Translation & Context NLP]]
- 16 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 4 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 4 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 4 edges to [[_COMMUNITY_Translation API Verification]]
- 3 edges to [[_COMMUNITY_Chunked AI Vocab Extraction]]
- 2 edges to [[_COMMUNITY_Input Sanitization & Translate]]
- 1 edge to [[_COMMUNITY_AI Provider Error & Discovery]]
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 1 edge to [[_COMMUNITY_Lexical Benchmark Runner]]

## Top bridge nodes
- [[re]] - degree 27, connects to 6 communities
- [[lookup_full_dict()]] - degree 22, connects to 6 communities
- [[lookup_full_dict_bulk()]] - degree 18, connects to 5 communities
- [[translate_text_gtx_single()]] - degree 8, connects to 4 communities
- [[sqlite3]] - degree 6, connects to 4 communities