---
type: community
cohesion: 0.12
members: 17
---

# XSS & Sanitization Security Tests

**Cohesion:** 0.12 - loosely connected
**Members:** 17 nodes

## Members
- [[dot-setUp()_1]] - code - test_security_redteam.py
- [[dot-setUpClass()_2]] - code - test_security_redteam.py
- [[dot-test_frontend_js_escaping_audit()]] - code - test_security_redteam.py
- [[dot-test_simulated_xss_dom_escaping_guarantee()]] - code - test_security_redteam.py
- [[dot-test_xss_in_all_word_metadata_fields()]] - code - test_security_redteam.py
- [[dot-test_xss_in_thesaurus_query_rejected()]] - code - test_security_redteam.py
- [[dot-test_xss_payloads_in_document_upload()]] - code - test_security_redteam.py
- [[dot-test_xss_payloads_in_word_creation()]] - code - test_security_redteam.py
- [[Audit the static JavaScript client (app.js) to ensure 100% safe DOM…]] - rationale - test_security_redteam.py
- [[Inject comprehensive XSS payloads into word fields and verify they are stored…]] - rationale - test_security_redteam.py
- [[Simulate frontend escapeHtml on all OWASP Top 10 XSS payloads to mathematically…]] - rationale - test_security_redteam.py
- [[Test Suite 1 Red Team XSS Injection Testing. Verifies that all user-supplied…]] - rationale - test_security_redteam.py
- [[TestRedTeamXSS]] - code - test_security_redteam.py
- [[Upload text document containing diverse XSS vectors. Verify the document is…]] - rationale - test_security_redteam.py
- [[Verify XSS resilience across every field ipa, pos, example_sentence,…]] - rationale - test_security_redteam.py
- [[Verify that thesaurus endpoint strictly blocks and rejects XSS injection…]] - rationale - test_security_redteam.py
- [[py_escape_html()]] - code - test_security_redteam.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/XSS__Sanitization_Security_Tests
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_SQLite Database CRUD]]
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[TestRedTeamXSS]] - degree 10, connects to 1 community
- [[dot-setUp()_1]] - degree 2, connects to 1 community
- [[dot-setUpClass()_2]] - degree 2, connects to 1 community