"""
Automated Verification Suite for Multi-Provider AI API Key, Security & Routing.
Runs completely offline and deterministically using mocked HTTP sessions.
"""
import io
import json
import os
import sys
from typing import Any, Callable, Dict, List, Optional
from unittest.mock import MagicMock

import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import app.database as app_db
import app.main as app_main
import app.vocab_engine as vocab_engine
from app.ai_client import (
    AI_PROVIDERS,
    ALLOWED_GEMINI_MODELS,
    DEFAULT_GEMINI_MODEL,
    FALLBACK_GEMINI_MODELS,
    LEGACY_GEMINI_MODEL_ALIASES,
    call_ai_json,
    extract_gemini_text,
    get_providers_metadata,
    normalize_model,
    normalize_provider,
    parse_json_from_llm,
    redact_secret,
    resolve_effective_ai_config,
    resolve_gemini_fallback_models,
    sanitize_api_key,
    test_ai_connection as check_ai_connection,
    validate_base_url,
)


class FakeHTTPResponse:
    """Minimal deterministic HTTP response mock."""

    def __init__(
        self,
        status_code: int = 200,
        json_data: Optional[Any] = None,
        text: str = "",
        headers: Optional[Dict[str, str]] = None,
    ):
        self.status_code = status_code
        self._json_data = json_data
        self.text = text if text else (json.dumps(json_data) if json_data is not None else "")
        self.content = self.text.encode("utf-8")
        self.headers = headers or {"Content-Type": "application/json"}

    def json(self) -> Any:
        if self._json_data is not None:
            return self._json_data
        return json.loads(self.text)


class FakeHTTPSession:
    """Thread-safe mocked requests.Session recording all calls."""

    def __init__(self, handler: Callable[[str, str, Dict[str, Any]], Any]):
        self.handler = handler
        self.calls: List[Dict[str, Any]] = []

    def post(self, url: str, **kwargs: Any) -> Any:
        self.calls.append({"method": "POST", "url": url, "kwargs": kwargs})
        res = self.handler("POST", url, kwargs)
        if isinstance(res, Exception):
            raise res
        return res

    def get(self, url: str, **kwargs: Any) -> Any:
        self.calls.append({"method": "GET", "url": url, "kwargs": kwargs})
        res = self.handler("GET", url, kwargs)
        if isinstance(res, Exception):
            raise res
        return res


@pytest.fixture(autouse=True)
def clean_ai_env(monkeypatch):
    """Ensure host AI env variables do not leak into deterministic tests."""
    for env_var in (
        "GEMINI_API_KEY",
        "OPENAI_API_KEY",
        "GROQ_API_KEY",
        "OPENROUTER_API_KEY",
        "DEEPSEEK_API_KEY",
        "CUSTOM_AI_API_KEY",
    ):
        monkeypatch.delenv(env_var, raising=False)


@pytest.fixture()
def isolated_db(tmp_path):
    """Use an isolated temporary SQLite DB for endpoint tests."""
    db_file = str(tmp_path / "test_ai_vocab.db")
    orig_db_path = app_db.DB_PATH
    app_db.DB_PATH = db_file
    app_db.init_db()
    try:
        yield db_file
    finally:
        app_db.DB_PATH = orig_db_path


@pytest.fixture()
def clear_caches():
    """Clear in-memory thesaurus & rate limit caches between tests."""
    if hasattr(vocab_engine, "_THESAURUS_CACHE"):
        cache = vocab_engine._THESAURUS_CACHE
        if hasattr(cache, "clear"):
            cache.clear()
        elif hasattr(cache, "_cache"):
            cache._cache.clear()
    if hasattr(app_main, "_TRANSLATE_CACHE") and hasattr(app_main._TRANSLATE_CACHE, "_cache"):
        app_main._TRANSLATE_CACHE._cache.clear()
    if hasattr(app_main, "_RATE_LIMIT_STORE"):
        app_main._RATE_LIMIT_STORE.clear()
    yield


@pytest.fixture()
def patch_http_session(monkeypatch):
    """Factory fixture to patch HTTP sessions across main, vocab_engine, and ai_client."""
    def _apply(fake_session: FakeHTTPSession):
        monkeypatch.setattr(vocab_engine, "get_http_session", lambda: fake_session)
        monkeypatch.setattr(app_main, "get_http_session", lambda: fake_session)
        import app.ai_client as ai_client_mod
        monkeypatch.setattr(ai_client_mod.requests, "Session", lambda: fake_session)
        if hasattr(ai_client_mod, "get_http_session"):
            monkeypatch.setattr(ai_client_mod, "get_http_session", lambda: fake_session)
        return fake_session

    return _apply


@pytest.fixture()
def client(isolated_db, clear_caches):
    return TestClient(app_main.app)


# ==============================================================================
# 1. KEY SANITIZATION, REDACTION, NORMALIZATION & SSRF VALIDATION
# ==============================================================================

class TestKeySanitizationAndSSRF:
    def test_sanitize_api_key_strips_bearer_quotes_newlines_and_zero_width(self):
        raw = "  \"Bearer \u200b\ufeffAIzaSyTestKey1234567890\r\n\"  "
        assert sanitize_api_key(raw) == "AIzaSyTestKey1234567890"

        raw_single = "'bearer sk-test-openai-998877'\n"
        assert sanitize_api_key(raw_single) == "sk-test-openai-998877"

        assert sanitize_api_key(None) == ""
        assert sanitize_api_key("   ") == ""

    def test_sanitize_api_key_rejects_non_ascii(self):
        with pytest.raises(ValueError):
            sanitize_api_key("AIzaSyKhóaBíMậtTiếngViệt")
        with pytest.raises(ValueError):
            sanitize_api_key("sk-test-\x07-ctrl")

    def test_redact_secret(self):
        secret = "AIzaSySuperSecretKeyValue98765"
        msg = f"Connection failed using key {secret} at endpoint"
        redacted = redact_secret(msg, secret)
        assert secret not in redacted
        assert "[REDACTED_API_KEY]" in redacted

        # Secrets shorter than 4 chars should not corrupt arbitrary text
        assert redact_secret("hello abc world", "abc") == "hello abc world"
        assert redact_secret("hello world", None) == "hello world"

    def test_provider_and_model_normalization(self):
        assert normalize_provider(None) == "gemini"
        assert normalize_provider("OPENAI") == "openai"
        assert normalize_provider("unknown-provider") == "gemini"

        assert normalize_model("gemini", "gemini-1.5-flash") == "gemini-3.8-flash"
        assert normalize_model("gemini", "gemini-2.0-flash") == "gemini-3.8-flash"
        assert normalize_model("gemini", "gemini-2.5-flash") == "gemini-3.8-flash"
        assert normalize_model("gemini", "gemini-2.5-flash-lite") == "gemini-3.5-flash-lite"
        assert normalize_model("gemini", "gemini-2.5-pro") == "gemini-4-argon"
        assert normalize_model("gemini", "gemini-1.5-pro") == "gemini-4-argon"
        assert normalize_model("gemini", "gemini-4-neon") == "gemini-4-neon"
        assert normalize_model("gemini", "") == DEFAULT_GEMINI_MODEL
        assert normalize_model("openai", "gpt-6-luna") == "gpt-6-luna"
        assert normalize_model("custom", "llama3.2:latest") == "llama3.2:latest"
        assert normalize_model("custom", "../bad model") == "llama3.2"

        models = resolve_gemini_fallback_models("gemini-4-argon", max_models=3)
        assert models[0] == "gemini-4-argon"
        assert len(models) <= 3

    @pytest.mark.parametrize("bad_url", [
        "http://169.254.169.254/latest/meta-data",
        "http://169.254.170.2/v2/credentials",
        "http://metadata.google.internal/computeMetadata/v1",
        "http://[fd00:ec2::254]/latest",
        "file:///etc/passwd",
        "ftp://internal.corp/v1",
        "javascript:alert(1)",
        "https://",
        "not-a-url",
    ])
    def test_validate_base_url_blocks_ssrf_and_invalid_schemes(self, bad_url):
        with pytest.raises(ValueError):
            validate_base_url(bad_url)

    def test_validate_base_url_allows_valid_http_localhost_and_https(self, monkeypatch):
        import socket
        import app.ai_client as ai_client_mod

        monkeypatch.setattr(
            ai_client_mod.socket,
            "getaddrinfo",
            lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
        )
        assert validate_base_url("https://api.example.com/v1/") == "https://api.example.com/v1"
        monkeypatch.setenv("ALLOW_LOCAL_AI", "1")
        assert validate_base_url("http://localhost:11434/v1/") == "http://localhost:11434/v1"
        assert validate_base_url("http://127.0.0.1:8080/v1") == "http://127.0.0.1:8080/v1"


# ==============================================================================
# 2. GEMINI 2.5 THINKING-PART EXTRACTION & JSON PARSING
# ==============================================================================

class TestGeminiThinkingAndJsonParsing:
    def test_extract_gemini_text_skips_thought_parts(self):
        gemini_25_response = {
            "candidates": [
                {
                    "content": {
                        "parts": [
                            {"thought": True, "text": "Let me think step by step about JSON..."},
                            {"text": '{"translated_text": "Xin chào", "notes": "Lời chào"}'},
                        ]
                    }
                }
            ]
        }
        extracted = extract_gemini_text(gemini_25_response)
        assert "Let me think" not in extracted
        parsed = parse_json_from_llm(extracted)
        assert parsed["translated_text"] == "Xin chào"

    def test_parse_json_from_llm_strips_fences_and_prose(self):
        raw = 'Here is the JSON result:\n```json\n{"word": "resilient", "pos": "adj"}\n```\nHope this helps!'
        parsed = parse_json_from_llm(raw)
        assert parsed == {"word": "resilient", "pos": "adj"}

        raw_arr = 'Output:\n[{"word": "ephemeral"}]\nDone.'
        parsed_arr = parse_json_from_llm(raw_arr)
        assert parsed_arr == [{"word": "ephemeral"}]


# ==============================================================================
# 3. PROVIDERS METADATA & KEY TESTING ENDPOINTS
# ==============================================================================

class TestProvidersAndKeyTestingEndpoints:
    def test_get_providers_returns_all_expected_and_never_leaks_env_keys(self, client, monkeypatch):
        secret_gem = "AIzaSyEnvSecretGeminiKey1234567890"
        secret_oai = "sk-EnvSecretOpenAIKey1234567890"
        monkeypatch.setenv("GEMINI_API_KEY", secret_gem)
        monkeypatch.setenv("OPENAI_API_KEY", secret_oai)

        res = client.get("/api/ai/providers")
        assert res.status_code == 200
        data = res.json()
        assert data["default_provider"] == "gemini"
        provider_ids = {p["id"] if isinstance(p, dict) else p for p in data["providers"]}
        assert {"gemini", "openai", "groq", "openrouter", "deepseek", "custom"}.issubset(provider_ids)
        assert data["server_keys_configured"]["gemini"] is True
        assert data["server_keys_configured"]["openai"] is True
        assert data["server_keys_configured"]["groq"] is False
        assert secret_gem not in res.text
        assert secret_oai not in res.text

    def test_header_only_key_works_without_422(self, client, patch_http_session):
        def handler(method, url, kwargs):
            return FakeHTTPResponse(200, {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})

        patch_http_session(FakeHTTPSession(handler))

        res1 = client.post(
            "/api/test-gemini-key",
            json={},
            headers={"X-Gemini-API-Key": "AIzaSyHeaderOnlyValidKey123456789"},
        )
        assert res1.status_code == 200
        d1 = res1.json()
        assert d1["valid"] is True
        assert d1["provider"] == "gemini"
        assert isinstance(d1["latency_ms"], int)

        res2 = client.post(
            "/api/test-ai-key",
            json={"provider": "gemini"},
            headers={"X-AI-API-Key": "AIzaSyHeaderOnlyValidKey987654321"},
        )
        assert res2.status_code == 200
        assert res2.json()["valid"] is True

    def test_invalid_gemini_key_400_aborts_immediately_without_retrying_fallbacks(self, client, patch_http_session):
        fake_key = "AIzaSyInvalidKeyAbortImmediately123"

        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                400,
                {
                    "error": {
                        "code": 400,
                        "message": f"API key not valid. Please pass a valid API key. ({fake_key})",
                        "status": "INVALID_ARGUMENT",
                        "details": [{"reason": "API_KEY_INVALID"}],
                    }
                },
            )

        session = patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/test-gemini-key",
            json={"model": "gemini-3.8-flash"},
            headers={"X-Gemini-API-Key": fake_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["valid"] is False
        assert fake_key not in res.text
        assert len(session.calls) == 1, f"Expected immediate abort (1 call), got {len(session.calls)} calls"

    @pytest.mark.parametrize("status_code", [401, 403, 429])
    def test_gemini_http_error_statuses_and_redaction(self, client, patch_http_session, status_code):
        fake_key = f"AIzaSySecretStatus{status_code}TestKey99999"

        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                status_code,
                {"error": {"message": f"Rejected key {fake_key} with status {status_code}"}},
            )

        session = patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/test-ai-key",
            json={"provider": "gemini"},
            headers={"X-AI-API-Key": fake_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["valid"] is False
        assert fake_key not in res.text
        if status_code in (401, 403):
            assert len(session.calls) == 1

    def test_openai_groq_and_custom_providers_test_key(self, client, patch_http_session, monkeypatch):
        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                200,
                {"choices": [{"message": {"content": "OK"}}]},
            )

        session = patch_http_session(FakeHTTPSession(handler))

        # OpenAI
        r_oai = client.post(
            "/api/test-ai-key",
            json={"provider": "openai", "model": "gpt-6-luna"},
            headers={"X-AI-API-Key": "sk-openai-valid-mock-12345"},
        )
        assert r_oai.status_code == 200
        assert r_oai.json()["valid"] is True
        assert r_oai.json()["provider"] == "openai"
        assert "api.openai.com/v1/chat/completions" in session.calls[-1]["url"]

        # Groq
        r_groq = client.post(
            "/api/test-ai-key",
            json={"provider": "groq", "model": "openai/gpt-oss-20b"},
            headers={"X-AI-API-Key": "gsk_groq_valid_mock_12345"},
        )
        assert r_groq.status_code == 200
        assert r_groq.json()["valid"] is True
        assert r_groq.json()["provider"] == "groq"
        assert "api.groq.com/openai/v1/chat/completions" in session.calls[-1]["url"]

        # Custom (Ollama local without API key; opt-in via ALLOW_LOCAL_AI=1)
        monkeypatch.setenv("ALLOW_LOCAL_AI", "1")
        r_custom = client.post(
            "/api/test-ai-key",
            json={"provider": "custom", "model": "llama3.2", "base_url": "http://localhost:11434/v1"},
        )
        assert r_custom.status_code == 200
        assert r_custom.json()["valid"] is True
        assert r_custom.json()["provider"] == "custom"
        assert session.calls[-1]["url"] == "http://localhost:11434/v1/chat/completions"

    def test_secret_redacted_on_network_exception(self, client, patch_http_session):
        fake_key = "sk-openai-exception-leak-test-99999"

        def handler(method, url, kwargs):
            raise RuntimeError(f"Upstream failure for Bearer {fake_key}")

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/test-ai-key",
            json={"provider": "openai"},
            headers={"X-AI-API-Key": fake_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["valid"] is False
        assert fake_key not in res.text


# ==============================================================================
# 4. SMART TRANSLATE ENDPOINT
# ==============================================================================

class TestSmartTranslateAI:
    def test_translate_smart_uses_ai_when_key_header_provided(self, client, patch_http_session):
        ai_payload = {
            "translated_text": "Sự kiên cường giúp sinh viên vượt qua nghịch cảnh học thuật.",
            "notes": "Câu sử dụng từ vựng học thuật trang trọng.",
            "vocabulary": [
                {
                    "word": "resilience",
                    "ipa": "/rɪˈzɪl.jəns/",
                    "pos": "noun",
                    "meaning_vi": "sự kiên cường, khả năng phục hồi",
                    "cefr_level": "C1",
                }
            ],
        }

        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                200,
                {
                    "candidates": [
                        {
                            "content": {
                                "parts": [
                                    {"thought": True, "text": "thinking..."},
                                    {"text": json.dumps(ai_payload, ensure_ascii=False)},
                                ]
                            }
                        }
                    ]
                },
            )

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/translate-smart",
            json={
                "text": "Resilience helps students overcome academic adversity.",
                "source_lang": "en",
                "target_lang": "vi",
            },
            headers={"X-Gemini-API-Key": "AIzaSyTranslateValidMockKey12345"},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["engine"] == "ai"
        assert data["ai_provider"] == "gemini"
        assert "Sự kiên cường giúp sinh viên vượt qua nghịch cảnh học thuật" in data["translated_text"]
        assert "Câu sử dụng từ vựng học thuật trang trọng" in data["notes"]
        assert any(v["word"] == "resilience" for v in data["vocabulary"])

    def test_translate_smart_falls_back_cleanly_to_offline_without_leaking_key(self, client, patch_http_session):
        secret_key = "sk-groq-secret-translate-fail-99999"

        def handler(method, url, kwargs):
            if "api.groq.com" in url:
                return FakeHTTPResponse(500, {"error": {"message": f"Server error for {secret_key}"}})
            if "translate.googleapis.com" in url:
                return FakeHTTPResponse(200, [[["Sự kiên cường là điều thiết yếu.", "Resilience is essential.", None, None]]])
            return FakeHTTPResponse(500, {})

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/translate-smart",
            json={"text": "Resilience is essential.", "source_lang": "en", "target_lang": "vi"},
            headers={"X-AI-Provider": "groq", "X-AI-API-Key": secret_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["engine"] == "offline"
        assert secret_key not in res.text
        assert data["translated_text"]


# ==============================================================================
# 5. THESAURUS ENDPOINT (TIMEOUT + CACHE SEPARATION)
# ==============================================================================

class TestThesaurusAIAndCacheSeparation:
    def test_thesaurus_offline_cache_does_not_shadow_subsequent_ai_lookup(self, client, patch_http_session):
        ai_calls = []

        def handler(method, url, kwargs):
            if "api.openai.com" in url:
                ai_calls.append(kwargs)
                return FakeHTTPResponse(
                    200,
                    {
                        "choices": [
                            {
                                "message": {
                                    "content": json.dumps({
                                        "word": "ephemeral",
                                        "ipa": "/ɪˈfɛm.ər.əl/",
                                        "pos": "adjective",
                                        "cefr_level": "C2",
                                        "meaning_vi": "ngắn ngủi, phù du (AI)",
                                        "example_sentence": "Fame in the digital era is often ephemeral.",
                                        "example_vi": "Danh tiếng trong kỷ nguyên số thường rất phù du.",
                                        "synonyms": [
                                            {"word": "transient", "meaning_vi": "tạm thời", "pos": "adjective"},
                                            {"word": "fleeting", "meaning_vi": "thoáng qua", "pos": "adjective"},
                                            {"word": "momentary", "meaning_vi": "chốc lát", "pos": "adjective"},
                                            {"word": "short-lived", "meaning_vi": "ngắn ngủi", "pos": "adjective"},
                                            {"word": "brief", "meaning_vi": "ngắn gọn", "pos": "adjective"},
                                            {"word": "impermanent", "meaning_vi": "không lâu dài", "pos": "adjective"},
                                        ],
                                        "antonyms": [
                                            {"word": "permanent", "meaning_vi": "vĩnh viễn", "pos": "adjective"},
                                            {"word": "enduring", "meaning_vi": "bền bỉ", "pos": "adjective"},
                                        ],
                                    })
                                }
                            }
                        ]
                    },
                )
            # Offline datamuse / GTX mock
            return FakeHTTPResponse(200, [])

        patch_http_session(FakeHTTPSession(handler))

        # Step 1: Offline lookup first -> populates offline cache
        res_off = client.get("/api/thesaurus?word=ephemeral")
        assert res_off.status_code == 200
        d_off = res_off.json()
        assert d_off.get("engine") == "offline"
        assert len(ai_calls) == 0

        # Step 2: Subsequent AI lookup for the SAME word must NOT hit offline cache
        res_ai = client.get(
            "/api/thesaurus?word=ephemeral",
            headers={"X-AI-Provider": "openai", "X-AI-API-Key": "sk-openai-thesaurus-test-1234"},
        )
        assert res_ai.status_code == 200
        d_ai = res_ai.json()
        assert len(ai_calls) == 1, "Offline cache shadowed subsequent AI thesaurus lookup!"
        assert ai_calls[0].get("timeout", 0) >= 5.0
        assert d_ai["engine"] == "ai"
        assert d_ai["ai_provider"] == "openai"
        assert "phù du" in d_ai["meaning_vi"]


# ==============================================================================
# 6. UPLOAD ENDPOINT (MULTI-PROVIDER HEADERS & EARLY AUTH ABORT)
# ==============================================================================

class TestUploadAIHeadersAndEarlyAuthAbort:
    def test_upload_accepts_multi_provider_headers_and_returns_ai_mode(self, client, patch_http_session):
        extracted_items = [
            {
                "word": "adversity",
                "ipa": "/ədˈvɜː.sə.ti/",
                "pos": "noun",
                "meaning_vi": "nghịch cảnh",
                "example_sentence": "Resilience helps people overcome adversity.",
                "distractors": ["niềm vui", "thành công", "sự lười biếng"],
                "cefr_level": "C1",
            },
            {
                "word": "perseverance",
                "ipa": "/ˌpɜː.sɪˈvɪə.rəns/",
                "pos": "noun",
                "meaning_vi": "sự kiên trì",
                "example_sentence": "Success requires perseverance and resilience.",
                "distractors": ["sự bỏ cuộc", "sự do dự", "sự cẩu thả"],
                "cefr_level": "B2",
            },
        ]

        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                200,
                {"choices": [{"message": {"content": json.dumps(extracted_items)}}]},
            )

        patch_http_session(FakeHTTPSession(handler))

        content = (
            b"Resilience helps students overcome academic adversity with perseverance and dedication. "
            b"Critical thinking transforms difficult challenges into meaningful opportunities."
        )
        res = client.post(
            "/api/upload",
            files={"file": ("study_notes.txt", io.BytesIO(content), "text/plain")},
            data={"max_words": "10"},
            headers={
                "X-AI-Provider": "deepseek",
                "X-AI-Model": "deepseek-flash",
                "X-AI-API-Key": "sk-deepseek-upload-valid-12345",
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["extraction_mode"] == "ai"
        assert data["ai_provider"] == "deepseek"
        assert data["ai_model"] == "deepseek-flash"
        assert data["extracted_count"] >= 2

    def test_upload_aborts_early_on_auth_failure_and_falls_back_to_offline(self, client, patch_http_session):
        secret_key = "AIzaSyInvalidUploadAbortKey123456"

        def handler(method, url, kwargs):
            return FakeHTTPResponse(
                401,
                {"error": {"status": "UNAUTHENTICATED", "message": f"Invalid key {secret_key}"}},
            )

        session = patch_http_session(FakeHTTPSession(handler))

        # > 25,000 chars -> splits into multiple 12,000-char chunks; auth abort must stop extra calls
        sentence = "Resilience, perseverance, and critical methodology improve academic vocabulary retention. "
        large_text = (sentence * 350).encode("utf-8")

        res = client.post(
            "/api/upload",
            files={"file": ("large_doc.txt", io.BytesIO(large_text), "text/plain")},
            data={"max_words": "20"},
            headers={
                "X-AI-Provider": "gemini",
                "X-Gemini-API-Key": secret_key,
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["extraction_mode"] == "offline"
        assert data["extracted_count"] > 0
        assert secret_key not in res.text
        assert data.get("ai_warning")
        # Multi-chunk document (3 chunks) should abort AI calls early on auth error (<= 4 Gemini calls even with concurrent workers)
        ai_calls = [c for c in session.calls if "generativelanguage.googleapis.com" in c["url"]]
        assert len(ai_calls) <= 4, f"Expected early auth abort across chunks, got {len(ai_calls)} AI calls"


# ==============================================================================
# 7. LIVE MODEL DISCOVERY (/api/ai/models) & SELF-HEALING CONNECTION TEST
# ==============================================================================

class TestLiveModelDiscoveryAndSelfHealing:
    def test_list_gemini_models_filters_non_chat_and_legacy_and_redacts_key(self, client, patch_http_session):
        secret_key = "AIzaSyLiveModelsSecretGeminiKey1234"

        def handler(method, url, kwargs):
            if "/v1beta/models" in url and method == "GET":
                return FakeHTTPResponse(
                    200,
                    {
                        "models": [
                            {"name": "models/gemini-2.0-flash", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-1.5-pro", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/text-embedding-004", "supportedGenerationMethods": ["embedContent"]},
                            {"name": "models/gemini-3.8-flash-tts", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-4-neon", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.8-flash", "supportedGenerationMethods": ["generateContent"]},
                            {"name": "models/gemini-3.5-flash-lite", "supportedGenerationMethods": ["generateContent"]},
                        ]
                    },
                )
            return FakeHTTPResponse(404, {})

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/ai/models",
            json={"provider": "gemini"},
            headers={"X-AI-API-Key": secret_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["source"] == "live"
        models = data["models"]
        assert "gemini-3.8-flash" in models
        assert "gemini-3.5-flash-lite" in models
        assert "gemini-4-neon" in models
        assert "gemini-2.0-flash" not in models
        assert "gemini-1.5-pro" not in models
        assert "text-embedding-004" not in models
        assert "gemini-3.8-flash-tts" not in models
        assert secret_key not in res.text

    def test_list_openai_compat_models_filters_and_blocks_ssrf(self, client, patch_http_session):
        secret_key = "sk-openai-models-list-secret-99999"

        def handler(method, url, kwargs):
            if url.endswith("/models") and method == "GET":
                return FakeHTTPResponse(
                    200,
                    {
                        "data": [
                            {"id": "whisper-1"},
                            {"id": "text-embedding-3-large"},
                            {"id": "gpt-image-2.6"},
                            {"id": "gpt-6.2-sol"},
                            {"id": "gpt-6-luna"},
                        ]
                    },
                )
            return FakeHTTPResponse(404, {})

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/ai/models",
            json={"provider": "openai"},
            headers={"X-AI-API-Key": secret_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["source"] == "live"
        assert data["models"] == ["gpt-6-luna", "gpt-6.2-sol"]
        assert secret_key not in res.text

        # SSRF blocked for custom metadata URL
        res_ssrf = client.post(
            "/api/ai/models",
            json={"provider": "custom", "base_url": "http://169.254.169.254/latest"},
        )
        assert res_ssrf.status_code == 200
        d_ssrf = res_ssrf.json()
        assert d_ssrf["success"] is False
        assert d_ssrf["source"] == "default"

    def test_gemini_test_connection_self_heals_from_404_via_live_models(self, client, patch_http_session):
        fake_key = "AIzaSySelfHealGeminiKey1234567890"

        def handler(method, url, kwargs):
            if method == "GET" and "/v1beta/models" in url:
                return FakeHTTPResponse(
                    200,
                    {
                        "models": [
                            {"name": "models/gemini-4.5-flash", "supportedGenerationMethods": ["generateContent"]},
                        ]
                    },
                )
            if method == "POST" and "gemini-4.5-flash:generateContent" in url:
                return FakeHTTPResponse(200, {"candidates": [{"content": {"parts": [{"text": "OK"}]}}]})
            if method == "POST":
                return FakeHTTPResponse(404, {"error": {"status": "NOT_FOUND", "message": "Model not found"}})
            return FakeHTTPResponse(404, {})

        patch_http_session(FakeHTTPSession(handler))
        res = client.post(
            "/api/test-ai-key",
            json={"provider": "gemini", "model": "gemini-3.8-flash"},
            headers={"X-AI-API-Key": fake_key},
        )
        assert res.status_code == 200
        data = res.json()
        assert data["valid"] is True
        assert data["model"] == "gemini-4.5-flash"
        assert fake_key not in res.text

    def test_call_ai_json_self_heals_from_404_via_live_models(self, patch_http_session):
        from app.ai_client import call_ai_json

        fake_key = "AIzaSyCallJsonSelfHeal1234567890"

        def handler(method, url, kwargs):
            if method == "GET" and "/v1beta/models" in url:
                return FakeHTTPResponse(
                    200,
                    {
                        "models": [
                            {"name": "models/gemini-4.5-flash", "supportedGenerationMethods": ["generateContent"]},
                        ]
                    },
                )
            if method == "POST" and "gemini-4.5-flash:generateContent" in url:
                return FakeHTTPResponse(
                    200,
                    {"candidates": [{"content": {"parts": [{"text": '{"ok": true}'}]}}]},
                )
            if method == "POST":
                return FakeHTTPResponse(404, {"error": {"status": "NOT_FOUND", "message": "Model not found"}})
            return FakeHTTPResponse(404, {})

        patch_http_session(FakeHTTPSession(handler))
        parsed, used_model, err = call_ai_json("Return JSON", "gemini", fake_key, "gemini-3.8-flash")
        assert err is None
        assert parsed == {"ok": True}
        assert used_model == "gemini-4.5-flash"

    def test_validate_base_url_blocks_ssrf_ipv6_and_link_local(self, monkeypatch):
        from app.ai_client import validate_base_url

        monkeypatch.setenv("ALLOW_LOCAL_AI", "1")
        assert validate_base_url("http://localhost:11434/v1") == "http://localhost:11434/v1"
        for dangerous in [
            "http://[::ffff:169.254.169.254]/v1",
            "http://100.100.100.200/latest/meta-data",
            "http://[fe80::1]/v1",
        ]:
            with pytest.raises(ValueError):
                validate_base_url(dangerous)

    def test_tts_length_cap_and_no_wildcard_cors(self, client, patch_http_session):
        res_long = client.get("/api/tts?text=" + ("a" * 501))
        assert res_long.status_code == 400

        def tts_handler(method, url, kwargs):
            return FakeHTTPResponse(200, text="ID3" + ("X" * 100), headers={"Content-Type": "audio/mpeg"})

        patch_http_session(FakeHTTPSession(tts_handler))
        res_ok = client.get("/api/tts?text=hello")
        assert res_ok.status_code == 200
        assert res_ok.headers.get("access-control-allow-origin") != "*"
        assert res_ok.headers.get("x-content-type-options") == "nosniff"

    def test_batch_add_words_endpoint(self, client):
        res = client.post(
            "/api/words/batch",
            json={
                "words": [
                    {"word": "batchone", "meaning_vi": "một", "pos": "noun"},
                    {"word": "batchtwo", "meaning_vi": "hai", "pos": "verb"},
                ]
            },
        )
        assert res.status_code == 200
        data = res.json()
        assert data["success"] is True
        assert data["saved_count"] == 2
        assert len(data["words"]) == 2
