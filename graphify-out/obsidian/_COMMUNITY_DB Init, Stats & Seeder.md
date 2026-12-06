---
type: community
cohesion: 0.15
members: 14
---

# DB Init, Stats & Seeder

**Cohesion:** 0.15 - loosely connected
**Members:** 14 nodes

## Members
- [[dot-setUpClass()_3]] - code - test_security_redteam.py
- [[Khởi tạo các bảng cơ sở dữ liệu, chỉ mục tối ưu và tự động migration nếu cần.]] - rationale - app/database.py
- [[Khởi tạo database sạch và reset cache cho mỗi test.]] - rationale - test_edge_stress.py
- [[Seed script to pre-populate VocabMaster with initial rich vocabulary.]] - rationale - seed_data.py
- [[Thống kê tổng quan hiệu năng cao với một câu truy vấn tổng hợp duy nhất.]] - rationale - app/database.py
- [[Tạo kết nối SQLite có cấu hình an toàn.]] - rationale - app/database.py
- [[client()_1]] - code - test_edge_stress.py
- [[fixture_1]] - code
- [[get_connection()]] - code - app/database.py
- [[get_stats()]] - code - app/database.py
- [[init_db()]] - code - app/database.py
- [[seed_data.py]] - code - seed_data.py
- [[setup_test_env()]] - code - test_edge_stress.py
- [[test_database_crud()]] - code - test_app.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/DB_Init_Stats__Seeder
SORT file.name ASC
```

## Connections to other communities
- 12 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 9 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 4 edges to [[_COMMUNITY_FastAPI REST Endpoints]]
- 1 edge to [[_COMMUNITY_108K Offline Dictionary & GTX]]
- 1 edge to [[_COMMUNITY_Gemini JSON Parser Tests]]
- 1 edge to [[_COMMUNITY_E2E Isolated Test Fixture]]
- 1 edge to [[_COMMUNITY_XSS & Sanitization Security Tests]]
- 1 edge to [[_COMMUNITY_Secret Hygiene & Traversal Tests]]
- 1 edge to [[_COMMUNITY_SQL Injection Security Tests]]

## Top bridge nodes
- [[init_db()]] - degree 17, connects to 7 communities
- [[get_stats()]] - degree 10, connects to 3 communities
- [[test_database_crud()]] - degree 7, connects to 2 communities
- [[get_connection()]] - degree 5, connects to 2 communities
- [[seed_data.py]] - degree 5, connects to 1 community