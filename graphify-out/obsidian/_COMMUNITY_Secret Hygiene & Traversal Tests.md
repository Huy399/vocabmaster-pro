---
type: community
cohesion: 0.13
members: 15
---

# Secret Hygiene & Traversal Tests

**Cohesion:** 0.13 - loosely connected
**Members:** 15 nodes

## Members
- [[dot-setUpClass()_4]] - code - test_security_redteam.py
- [[dot-test_background_upload_magic_bytes_security()]] - code - test_security_redteam.py
- [[dot-test_gemini_key_never_leaked_in_thesaurus_response()]] - code - test_security_redteam.py
- [[dot-test_gemini_key_never_leaked_in_upload_response()]] - code - test_security_redteam.py
- [[dot-test_gemini_key_redaction_in_test_endpoint()]] - code - test_security_redteam.py
- [[dot-test_no_hardcoded_keys_in_client_assets()]] - code - test_security_redteam.py
- [[dot-test_static_directory_traversal_blocked()]] - code - test_security_redteam.py
- [[Call thesaurus with X-Gemini-API-Key header. Verify the key does not appear in…]] - rationale - test_security_redteam.py
- [[Scan static client files (index.html, app.js, style.css) to ensure no hardcoded…]] - rationale - test_security_redteam.py
- [[Test POST apitest-gemini-key with an invalid key. Verify that the key itself…]] - rationale - test_security_redteam.py
- [[Test Suite 3 Secret & API Key Hygiene Audit. Verifies that Google Translate,…]] - rationale - test_security_redteam.py
- [[TestSecretAndKeyHygiene]] - code - test_security_redteam.py
- [[Upload document with X-Gemini-API-Key header. Verify the key does not appear…]] - rationale - test_security_redteam.py
- [[Verify that POST apiupload-background strictly validates image Magic Bytes…]] - rationale - test_security_redteam.py
- [[Verify that the static file handler blocks path traversal attempts to access…]] - rationale - test_security_redteam.py

## Live Query (requires Dataview plugin)

```dataview
TABLE source_file, type FROM #community/Secret_Hygiene__Traversal_Tests
SORT file.name ASC
```

## Connections to other communities
- 1 edge to [[_COMMUNITY_DB Init, Stats & Seeder]]
- 1 edge to [[_COMMUNITY_Document Upload & Parsers]]

## Top bridge nodes
- [[TestSecretAndKeyHygiene]] - degree 9, connects to 1 community
- [[dot-setUpClass()_4]] - degree 2, connects to 1 community