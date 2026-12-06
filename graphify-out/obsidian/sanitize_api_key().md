---
source_file: "app/ai_client.py"
type: "code"
community: "API Key & SSRF Validation"
location: "L177"
tags:
  - graphify/code
  - graphify/EXTRACTED
  - community/API_Key__SSRF_Validation
---

# sanitize_api_key()

## Connections
- [[dot-test_sanitize_api_key_rejects_non_ascii()]] - `calls` [EXTRACTED]
- [[dot-test_sanitize_api_key_strips_bearer_quotes_newlines_and_zero_width()]] - `calls` [EXTRACTED]
- [[Strip quotes, whitespace, zero-width chars, CRLF, and leading Bearer; reject…]] - `rationale_for` [EXTRACTED]
- [[ai_client.py]] - `contains` [EXTRACTED]
- [[main.py]] - `imports` [EXTRACTED]
- [[resolve_effective_ai_config()]] - `calls` [EXTRACTED]
- [[test_ai_api_key.py]] - `imports` [EXTRACTED]
- [[test_ai_connection()]] - `calls` [EXTRACTED]
- [[vocab_engine.py]] - `imports` [EXTRACTED]

#graphify/code #graphify/EXTRACTED #community/API_Key__SSRF_Validation