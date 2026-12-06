---
source_file: "app/ai_client.py"
type: "code"
community: "API Key & SSRF Validation"
location: "L259"
tags:
  - graphify/code
  - graphify/EXTRACTED
  - community/API_Key__SSRF_Validation
---

# validate_base_url()

## Connections
- [[dot-test_validate_base_url_allows_valid_http_localhost_and_https()]] - `calls` [EXTRACTED]
- [[dot-test_validate_base_url_blocks_ssrf_and_invalid_schemes()]] - `calls` [EXTRACTED]
- [[Validate and normalize custom OpenAI-compatible base URL, blocking cloud…]] - `rationale_for` [EXTRACTED]
- [[ai_client.py]] - `contains` [EXTRACTED]
- [[main.py]] - `imports` [EXTRACTED]
- [[resolve_effective_ai_config()]] - `calls` [EXTRACTED]
- [[test_ai_api_key.py]] - `imports` [EXTRACTED]
- [[test_ai_connection()]] - `calls` [EXTRACTED]

#graphify/code #graphify/EXTRACTED #community/API_Key__SSRF_Validation