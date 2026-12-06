---
type: community
cohesion: 0.10
members: 21
---

# SQL Injection Security Tests

**Cohesion:** 0.10 - loosely connected
**Members:** 21 nodes

## Members
- [[dot-setUp()_2]] - code - test_security_redteam.py
- [[dot-test_ast_audit_parameterization_compliance()]] - code - test_security_redteam.py
- [[dot-test_sqli_in_document_operations()]] - code - test_security_redteam.py
- [[dot-test_sqli_in_review_endpoint()]] - code - test_security_redteam.py
- [[dot-test_sqli_in_status_filter()]] - code - test_security_redteam.py
- [[dot-test_sqli_in_word_creation_and_legitimate_apostrophes()]] - code - test_security_redteam.py
- [[dot-test_sqli_union_select_attack()]] - code - test_security_redteam.py
- [[dot-test_sqli_wildcard_escaping()]] - code - test_security_redteam.py
- [[dot-test_sqli_words_search_boolean_bypass()]] - code - test_security_redteam.py
- [[dot-test_sqli_words_search_stacked_drop_table()]] - code - test_security_redteam.py
- [[Attempt UNION SELECT extraction attack in search query. Verify that SQLite…]] - rationale - test_security_redteam.py
- [[Attempt stacked queries to drop tables '; DROP TABLE words; -- Verify that…]] - rationale - test_security_redteam.py
- [[Inject classic boolean-based SQLi bypass payloads into the search parameter.…]] - rationale - test_security_redteam.py
- [[Static Codebase Audit Parse appdatabase.py AST to verify that 100% of…]] - rationale - test_security_redteam.py
- [[Test LIKE wildcard search escaping for '%' and '_' characters. Ensure wildcard…]] - rationale - test_security_redteam.py
- [[Test Suite 2 SQLite Database Security & SQL Injection Resilience. Verifies…]] - rationale - test_security_redteam.py
- [[TestRedTeamSQLInjection]] - code - test_security_redteam.py
- [[Verify that GET apiwordsstatus=... uses parameterized queries.]] - rationale - test_security_redteam.py
- [[Verify that POST apiwordsreview is protected against injection.]] - rationale - test_security_redteam.py
- [[Verify that document retrieval and deletion endpoints are safe from SQLi.]] - rationale - test_security_redteam.py
- [[Verify that words with legitimate apostrophes (don't, can't, o'clock) work…]] - rationale - test_security_redteam.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/SQL_Injection_Security_Tests
SORT file.name ASC
```

## Connections to other communities
- 3 edges to [[_COMMUNITY_SQLite Database CRUD]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]

## Top bridge nodes
- [[TestRedTeamSQLInjection]] - degree 13, connects to 2 communities
- [[dot-test_sqli_in_word_creation_and_legitimate_apostrophes()]] - degree 3, connects to 1 community
- [[dot-test_sqli_words_search_stacked_drop_table()]] - degree 3, connects to 1 community
- [[dot-setUp()_2]] - degree 2, connects to 1 community