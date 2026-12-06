---
type: community
cohesion: 0.11
members: 18
---

# Offline Fallback Resilience Tests

**Cohesion:** 0.11 - loosely connected
**Members:** 18 nodes

## Members
- [[dot-test_complete_network_blackout_document_upload()]] - code - test_edge_stress.py
- [[dot-test_complete_network_blackout_thesaurus()]] - code - test_edge_stress.py
- [[dot-test_complete_network_blackout_translate()]] - code - test_edge_stress.py
- [[dot-test_datamuse_server_error_500_503()]] - code - test_edge_stress.py
- [[dot-test_datamuse_timeout_fallback()]] - code - test_edge_stress.py
- [[dot-test_google_translate_rate_limit_429_fallback()]] - code - test_edge_stress.py
- [[dot-test_offline_dictionary_capacity_and_integrity()]] - code - test_edge_stress.py
- [[dot-test_verb_with_to_prefix_offline_resolution()]] - code - test_edge_stress.py
- [[Endpoint apitranslate phải hoạt động tức thì offline cho tất cả từ trong từ…]] - rationale - test_edge_stress.py
- [[Khi Datamuse API bị Timeout, hệ thống phải tự động fallback về từ điển nội bộ…]] - rationale - test_edge_stress.py
- [[Khi Datamuse trả về 500 hoặc 503, ứng dụng vẫn hoạt động bình thường.]] - rationale - test_edge_stress.py
- [[Khi Google Translate trả về 429 Too Many Requests, fallback qua các tầng tiếp…]] - rationale - test_edge_stress.py
- [[Kiểm thử khả năng chịu lỗi mạng Datamuse timeout, Google Translate 429drop,…]] - rationale - test_edge_stress.py
- [[Kiểm tra kho từ điển offline BUILTIN_VOCAB_DB có trên 3,200 từ vựng và dữ liệu…]] - rationale - test_edge_stress.py
- [[Mô phỏng mất mạng 100% (ConnectionError). Tra cứu 10 từ vựng cốt lõi phải thành…]] - rationale - test_edge_stress.py
- [[TestNetworkResilienceAndOfflineFallback]] - code - test_edge_stress.py
- [[Từ có tiền tố 'to ' (động từ) hoặc mạo từ 'thea' phải tra được kho Offline khi…]] - rationale - test_edge_stress.py
- [[Xử lý tải tài liệu và bóc tách từ vựng hoàn toàn offline không cần internet.]] - rationale - test_edge_stress.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Offline_Fallback_Resilience_Tests
SORT file.name ASC
```

## Connections to other communities
- 2 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_Chunked AI Vocab Extraction]]
- 1 edge to [[_COMMUNITY_Smart Translation & Context NLP]]

## Top bridge nodes
- [[TestNetworkResilienceAndOfflineFallback]] - degree 10, connects to 1 community
- [[dot-test_complete_network_blackout_document_upload()]] - degree 3, connects to 1 community
- [[dot-test_google_translate_rate_limit_429_fallback()]] - degree 3, connects to 1 community
- [[dot-test_verb_with_to_prefix_offline_resolution()]] - degree 3, connects to 1 community