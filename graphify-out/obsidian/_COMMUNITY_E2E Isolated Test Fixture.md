---
type: community
cohesion: 0.29
members: 7
---

# E2E Isolated Test Fixture

**Cohesion:** 0.29 - loosely connected
**Members:** 7 nodes

## Members
- [[dot-make_pdf_bytes()]] - code - test_e2e_vocabmaster.py
- [[dot-setUpClass()]] - code - test_e2e_vocabmaster.py
- [[dot-tearDownClass()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_36_extract_pdf_text()]] - code - test_e2e_vocabmaster.py
- [[dot-test_t1_39_upload_pdf_endpoint()]] - code - test_e2e_vocabmaster.py
- [[Base class managing temporary isolated SQLite database and TestClient.]] - rationale - test_e2e_vocabmaster.py
- [[BaseVocabMasterTest]] - code - test_e2e_vocabmaster.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/E2E_Isolated_Test_Fixture
SORT file.name ASC
```

## Connections to other communities
- 4 edges to [[_COMMUNITY_Cloze & Feature E2E Tests]]
- 2 edges to [[_COMMUNITY_Document Upload & Parsers]]
- 2 edges to [[_COMMUNITY_E2E Study Lifecycle Tests]]
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 1 edge to [[_COMMUNITY_Bulk Delete & DB Clearing]]
- 1 edge to [[_COMMUNITY_SM-2 Algorithm & Tests]]
- 1 edge to [[_COMMUNITY_Real-World E2E User Journeys]]

## Top bridge nodes
- [[BaseVocabMasterTest]] - degree 12, connects to 6 communities
- [[dot-test_t1_36_extract_pdf_text()]] - degree 3, connects to 2 communities
- [[dot-setUpClass()]] - degree 2, connects to 1 community
- [[dot-test_t1_39_upload_pdf_endpoint()]] - degree 2, connects to 1 community