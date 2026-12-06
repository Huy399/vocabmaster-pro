---
source_file: "app/ai_client.py"
type: "rationale"
community: "API Key & SSRF Validation"
location: "L178"
tags:
  - graphify/rationale
  - graphify/EXTRACTED
  - community/API_Key__SSRF_Validation
---

# Strip quotes, whitespace, zero-width chars, CR/LF, and leading Bearer; reject…

## Connections
- [[sanitize_api_key()]] - `rationale_for` [EXTRACTED]

#graphify/rationale #graphify/EXTRACTED #community/API_Key__SSRF_Validation