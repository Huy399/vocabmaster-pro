"""Phase 1 Hardening TDD Regression & Security Test Suite.

Runs completely offline using isolated temporary SQLite DB and mocked HTTP/DNS.
"""
import json
import os
import re
import socket
import subprocess
import sys
from typing import Any, Callable, Dict, List, Optional

import pytest
from fastapi.testclient import TestClient

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

import app.ai_client as ai_client
import app.database as app_db
import app.main as app_main
import app.vocab_engine as vocab_engine
from app.exam_quiz import check_cloze_answer, normalize_en_spelling


class StreamingFakeResponse:
    """Deterministic HTTP response mock supporting headers, iter_content, close, and json."""

    def __init__(
        self,
        status_code: int = 200,
        json_data: Optional[Any] = None,
        text: str = "",
        headers: Optional[Dict[str, str]] = None,
        chunks: Optional[List[bytes]] = None,
    ):
        self.status_code = status_code
        self._json_data = json_data
        self.text = text if text else (json.dumps(json_data) if json_data is not None else "")
        self.content = self.text.encode("utf-8")
        self.headers = headers if headers is not None else {"Content-Type": "application/json"}
        self._chunks = chunks
        self.closed = False
        self.chunks_read = 0

    def iter_content(self, chunk_size: int = 65536):
        if self._chunks is not None:
            for ch in self._chunks:
                self.chunks_read += 1
                yield ch
            return
        data = self.content
        for i in range(0, len(data), chunk_size):
            self.chunks_read += 1
            yield data[i : i + chunk_size]

    def json(self) -> Any:
        if self._json_data is not None:
            return self._json_data
        return json.loads(self.text)

    def close(self) -> None:
        self.closed = True


class RecordingSession:
    """Offline mocked requests.Session recording all kwargs."""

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


@pytest.fixture()
def client(tmp_path, monkeypatch):
    db_file = str(tmp_path / "phase1.db")
    monkeypatch.setattr(app_db, "DB_PATH", db_file)
    app_db.init_db()
    app_main._RATE_LIMIT_STORE.clear()
    if hasattr(app_main._TRANSLATE_CACHE, "_cache"):
        app_main._TRANSLATE_CACHE._cache.clear()
    if hasattr(vocab_engine, "_THESAURUS_CACHE"):
        vocab_engine._THESAURUS_CACHE.clear()
    return TestClient(app_main.app)


# ============================================================================
# 1. Trap Quiz Wrong Distractor Quality
# ============================================================================


def test_trap_wrong_regular_distractor_uses_quality_2_and_resets_srs(client):
    res_add = client.post(
        "/api/words/manual",
        json={
            "word": "resilient",
            "meaning_vi": "kiên cường",
            "ipa": "/rɪˈzɪl.jənt/",
            "pos": "adjective",
            "example_sentence": "She is resilient.",
        },
    )
    assert res_add.status_code == 200
    word_id = res_add.json()["word"]["id"]

    # Build up repetitions first (2 good reviews)
    for _ in range(2):
        r_rev = client.post("/api/words/review", json={"word_id": word_id, "quality": 4, "mode": "flashcard"})
        assert r_rev.status_code == 200
    assert r_rev.json()["word"]["repetitions"] == 2

    # Choose a wrong regular distractor (index 2 != answer_index 0 and != trap_index 1)
    r_wrong = client.post(
        "/api/quiz/trap/answer",
        json={
            "word_id": word_id,
            "mode": "closest",
            "chosen_index": 2,
            "answer_index": 0,
            "trap_index": 1,
            "ms": 2200,
        },
    )
    assert r_wrong.status_code == 200
    body = r_wrong.json()
    assert body["correct"] is False
    assert body["quality"] == 2
    assert body["trap_type"] == "distractor"
    # quality < 3 must reset SM-2 repetitions to 0 and interval to 1
    assert body["word"]["repetitions"] == 0
    assert body["word"]["interval"] == 1

    # Reversal trap must still record quality = 1
    r_trap = client.post(
        "/api/quiz/trap/answer",
        json={
            "word_id": word_id,
            "mode": "closest",
            "chosen_index": 1,
            "answer_index": 0,
            "trap_index": 1,
            "ms": 2200,
        },
    )
    assert r_trap.status_code == 200
    assert r_trap.json()["quality"] == 1
    assert r_trap.json()["trap_type"] == "reversal"


# ============================================================================
# 2. /api/translate Query Parsing & is_tech_or_code
# ============================================================================


def test_translate_data_plus_science_not_hijacked_as_a_plus(client, monkeypatch):
    monkeypatch.setattr(app_main, "translate_text_gtx_single", lambda text, sl="en", tl="vi": "khoa học dữ liệu")

    res = client.get("/api/translate?word=data+science")
    assert res.status_code == 200
    body = res.json()
    assert body["word"] == "data science"
    assert body.get("untranslated") is not True
    assert "khoa học dữ liệu" in body["meaning_vi"]


@pytest.mark.parametrize("token", ["C++", "c++", "A+", "a+", "C#", "c#"])
def test_translate_exact_tech_tokens_still_recognized(client, token):
    res = client.get("/api/translate", params={"word": token})
    assert res.status_code == 200
    body = res.json()
    assert body.get("untranslated") is True
    assert body["pos"] == "unknown"


@pytest.mark.parametrize("word", ["select", "insert", "delete", "update"])
def test_translate_english_sql_homonyms_translate_normally(client, word):
    res = client.get("/api/translate", params={"word": word})
    assert res.status_code == 200
    body = res.json()
    assert body.get("untranslated") is not True
    assert body["pos"] != "unknown"
    assert body["meaning_vi"] and "Ký hiệu kỹ thuật" not in body["meaning_vi"]


# ============================================================================
# 3. Canonical UK/US Spelling Normalization & Python <-> Node Parity
# ============================================================================


def test_normalize_en_spelling_no_false_positives_and_variants():
    # Critical false-positive regressions fixed (no blind or\b -> our)
    assert normalize_en_spelling("for") != normalize_en_spelling("four")
    assert normalize_en_spelling("or") != normalize_en_spelling("our")
    assert normalize_en_spelling("door") != normalize_en_spelling("dour")
    assert normalize_en_spelling("floor") != normalize_en_spelling("flour")
    assert normalize_en_spelling("factor") == "factor"
    assert normalize_en_spelling("doctor") == "doctor"

    # Expected UK/US equivalences
    pairs = [
        ("color", "colour"),
        ("colors", "colours"),
        ("colorful", "colourful"),
        ("labor", "labour"),
        ("laborer", "labourer"),
        ("favor", "favour"),
        ("favorite", "favourite"),
        ("honor", "honour"),
        ("neighbor", "neighbour"),
        ("neighborhood", "neighbourhood"),
        ("behavior", "behaviour"),
        ("behavioral", "behavioural"),
        ("center", "centre"),
        ("theater", "theatre"),
        ("meter", "metre"),
        ("kilometer", "kilometre"),
        ("defense", "defence"),
        ("offense", "offence"),
        ("license", "licence"),
        ("catalog", "catalogue"),
        ("dialog", "dialogue"),
        ("traveling", "travelling"),
        ("traveled", "travelled"),
        ("traveler", "traveller"),
        ("canceled", "cancelled"),
        ("fulfill", "fulfil"),
        ("enroll", "enrol"),
        ("skillful", "skilful"),
        ("skeptical", "sceptical"),
        ("gray", "grey"),
        ("aging", "ageing"),
        ("judgment", "judgement"),
        ("program", "programme"),
        ("plow", "plough"),
        ("mold", "mould"),
        ("artifact", "artefact"),
        ("cozy", "cosy"),
        ("tire", "tyre"),
        ("curb", "kerb"),
        ("aluminum", "aluminium"),
        ("airplane", "aeroplane"),
        ("pajamas", "pyjamas"),
        ("draft", "draught"),
        ("realize", "realise"),
        ("realizes", "realises"),
        ("realized", "realised"),
        ("realizing", "realising"),
        ("organization", "organisation"),
        ("organizations", "organisations"),
        ("analyze", "analyse"),
        ("analyzes", "analyses"),
        ("analyzed", "analysed"),
        ("analyzing", "analysing"),
    ]
    for us, uk in pairs:
        assert normalize_en_spelling(us) == normalize_en_spelling(uk), f"Mismatch for {us} vs {uk}"
        assert check_cloze_answer(us, uk) is True


def test_normalize_en_spelling_python_node_parity():
    app_js_path = os.path.join(BASE_DIR, "app", "static", "app.js")
    with open(app_js_path, "r", encoding="utf-8") as f:
        js_src = f.read()

    if "UK_TO_US_SPELLING" not in js_src:
        pytest.skip("Frontend UK_TO_US_SPELLING not yet landed in app/static/app.js")

    sample_inputs = [
        "for", "four", "or", "our", "door", "dour", "factor", "doctor",
        "colour", "color", "colourful", "colorful", "labour", "labor",
        "favour", "favor", "favourite", "favorite", "honour", "honor",
        "neighbour", "neighbor", "neighbourhood", "neighborhood",
        "behaviour", "behavior", "behavioural", "behavioral",
        "centre", "center", "theatre", "theater", "metre", "meter",
        "litre", "liter", "fibre", "fiber", "defence", "defense",
        "offence", "offense", "licence", "license", "catalogue", "catalog",
        "dialogue", "dialog", "travelling", "traveling", "cancelled", "canceled",
        "fulfil", "fulfill", "skilful", "skillful", "sceptical", "skeptical",
        "grey", "gray", "judgement", "judgment", "programme", "program",
        "aluminium", "aluminum", "aeroplane", "airplane", "draught", "draft",
        "realize", "realise", "organization", "organisation",
        "organizations", "organisations", "analyze", "analyse",
        "analyzing", "analysing", "  A Colourful Organization for Labour  ",
    ]

    node_script = (
        "const fs = require('fs');\n"
        "const src = fs.readFileSync(process.argv[1], 'utf8');\n"
        "const mMap = src.match(/const\\s+UK_TO_US_SPELLING\\s*=\\s*\\{[\\s\\S]*?\\};/);\n"
        "const mFn = src.match(/function\\s+normalizeEnSpelling\\s*\\([^)]*\\)\\s*\\{[\\s\\S]*?\\n\\}/);\n"
        "if (!mMap || !mFn) { console.error('Missing JS definitions'); process.exit(2); }\n"
        "eval(mMap[0] + '\\n' + mFn[0]);\n"
        "const inputs = JSON.parse(process.argv[2]);\n"
        "console.log(JSON.stringify(inputs.map(x => normalizeEnSpelling(x))));\n"
    )
    proc = subprocess.run(
        ["node", "-e", node_script, app_js_path, json.dumps(sample_inputs)],
        capture_output=True,
        text=True,
        check=True,
        timeout=10,
    )
    js_outputs = json.loads(proc.stdout)
    py_outputs = [normalize_en_spelling(x) for x in sample_inputs]
    for inp, py_val, js_val in zip(sample_inputs, py_outputs, js_outputs):
        assert py_val == js_val, f"Parity mismatch for {inp!r}: py={py_val!r} vs js={js_val!r}"


# ============================================================================
# 4. SSRF Hardening (app/ai_client.py)
# ============================================================================


@pytest.mark.parametrize(
    "blocked_url",
    [
        "http://localhost:11434/v1",
        "http://localhost.localdomain:11434/v1",
        "http://127.0.0.1:8080/v1",
        "http://10.0.0.5:8080/v1",
        "http://172.16.0.5:8080/v1",
        "http://192.168.1.5:8080/v1",
        "http://100.64.0.1:8080/v1",
        "http://[::1]:8080/v1",
        "http://[::ffff:127.0.0.1]:8080/v1",
        "http://[::ffff:10.0.0.1]:8080/v1",
        "http://[fc00::1]/v1",
        "http://[fe80::1]/v1",
        "http://169.254.169.254/latest/meta-data",
        "http://0.0.0.0:8000/v1",
        "http://224.0.0.1/v1",
    ],
)
def test_validate_base_url_default_denies_all_non_global_ips(monkeypatch, blocked_url):
    monkeypatch.delenv("ALLOW_LOCAL_AI", raising=False)
    monkeypatch.delenv("BLOCK_LOCAL_AI", raising=False)
    with pytest.raises(ValueError):
        ai_client.validate_base_url(blocked_url)


def test_validate_base_url_allow_local_ai_opens_private_but_blocks_metadata(monkeypatch):
    monkeypatch.setenv("ALLOW_LOCAL_AI", "1")
    monkeypatch.delenv("BLOCK_LOCAL_AI", raising=False)

    assert ai_client.validate_base_url("http://localhost:11434/v1/") == "http://localhost:11434/v1"
    assert ai_client.validate_base_url("http://127.0.0.1:8080/v1") == "http://127.0.0.1:8080/v1"
    assert ai_client.validate_base_url("http://192.168.1.10:8080/v1") == "http://192.168.1.10:8080/v1"
    assert ai_client.validate_base_url("http://[::1]:11434/v1") == "http://[::1]:11434/v1"

    for always_blocked in [
        "http://169.254.169.254/latest/meta-data",
        "http://169.254.1.1/v1",
        "http://169.254.170.2/v2/credentials",
        "http://100.100.100.200/latest",
        "http://[fe80::1]/v1",
        "http://[::ffff:169.254.169.254]/v1",
        "http://metadata.google.internal/v1",
        "http://224.0.0.1/v1",
        "http://0.0.0.0/v1",
    ]:
        with pytest.raises(ValueError):
            ai_client.validate_base_url(always_blocked)


def test_validate_base_url_fails_closed_on_dns_errors(monkeypatch):
    monkeypatch.delenv("ALLOW_LOCAL_AI", raising=False)

    def _raise_gaierror(*args, **kwargs):
        raise socket.gaierror(-2, "Name or service not known")

    monkeypatch.setattr(ai_client.socket, "getaddrinfo", _raise_gaierror)
    with pytest.raises(ValueError):
        ai_client.validate_base_url("https://unresolvable.invalid/v1")

    monkeypatch.setattr(ai_client.socket, "getaddrinfo", lambda *a, **k: [])
    with pytest.raises(ValueError):
        ai_client.validate_base_url("https://empty-dns.invalid/v1")

    # Public global IP resolves cleanly
    monkeypatch.setattr(
        ai_client.socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )
    assert ai_client.validate_base_url("https://public-api.example/v1/") == "https://public-api.example/v1"


def test_outbound_ai_requests_disable_redirects_everywhere_including_retries(monkeypatch):
    # 1. OpenAI-compat 400 response_format retry branch + redirect blocking
    attempt_count = {"n": 0}

    def retry_handler(method, url, kwargs):
        attempt_count["n"] += 1
        if attempt_count["n"] == 1:
            return StreamingFakeResponse(400, text="response_format json_object unsupported")
        return StreamingFakeResponse(302, headers={"Location": "http://169.254.169.254/"})

    sess1 = RecordingSession(retry_handler)
    parsed, _, err = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess1)
    assert parsed is None
    assert err is not None
    assert len(sess1.calls) == 2
    assert all(c["kwargs"].get("allow_redirects") is False for c in sess1.calls)

    # 2. Gemini 404 self-heal live discovery + retry branch
    def gem_handler(method, url, kwargs):
        if method == "GET":
            return StreamingFakeResponse(
                200,
                {"models": [{"name": "models/gemini-4.5-flash", "supportedGenerationMethods": ["generateContent"]}]},
            )
        if "gemini-4.5-flash" in url:
            return StreamingFakeResponse(301, headers={"Location": "http://127.0.0.1/"})
        return StreamingFakeResponse(404, {"error": {"message": "not found"}})

    sess2 = RecordingSession(gem_handler)
    parsed2, _, err2 = ai_client.call_ai_json("Return JSON", "gemini", "AIzaSyTestKey1234567890", "gemini-3.8-flash", session=sess2)
    assert parsed2 is None
    assert err2 is not None
    assert len(sess2.calls) >= 2
    assert all(c["kwargs"].get("allow_redirects") is False for c in sess2.calls)

    # 3. list_provider_models & test_ai_connection on OpenAI & Gemini
    sess3 = RecordingSession(lambda m, u, kw: StreamingFakeResponse(302, headers={"Location": "http://169.254.169.254/"}))
    lm_res = ai_client.list_provider_models("openai", "sk-test-123456", session=sess3)
    assert lm_res["success"] is False
    tk_res = ai_client.test_ai_connection("openai", "sk-test-123456", "gpt-6-luna", session=sess3)
    assert tk_res["valid"] is False
    tk_gem = ai_client.test_ai_connection("gemini", "AIzaSyTestKey1234567890", "gemini-3.8-flash", session=sess3)
    assert tk_gem["valid"] is False
    assert all(c["kwargs"].get("allow_redirects") is False for c in sess3.calls)


def test_outbound_ai_response_size_cap_enforced_for_content_length_and_streaming():
    # Content-Length > 2MB rejected immediately without reading body
    big_cl_resp = StreamingFakeResponse(
        200,
        headers={"Content-Type": "application/json", "Content-Length": str(3 * 1024 * 1024)},
        chunks=[b"x" * 65536] * 50,
    )
    sess_cl = RecordingSession(lambda m, u, kw: big_cl_resp)
    parsed, _, err = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess_cl)
    assert parsed is None
    assert err is not None
    assert big_cl_resp.chunks_read == 0
    assert big_cl_resp.closed is True

    # Chunked streaming response without Content-Length exceeding 2MB aborts mid-stream
    stream_resp = StreamingFakeResponse(
        200,
        headers={"Content-Type": "application/json"},
        chunks=[b"a" * 65536] * 60,  # ~3.9 MB total; must abort around chunk 33
    )
    sess_st = RecordingSession(lambda m, u, kw: stream_resp)
    parsed2, _, err2 = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess_st)
    assert parsed2 is None
    assert err2 is not None
    assert stream_resp.chunks_read < 40
    assert stream_resp.closed is True


def test_outbound_ai_errors_never_expose_upstream_body_or_raw_exception():
    leak_body = "UPSTREAM_INTERNAL_DEBUG_TOKEN_XYZ_999"
    leak_exc = "INTERNAL_SOCKET_10_0_0_99_TRACEBACK"

    sess_body = RecordingSession(lambda m, u, kw: StreamingFakeResponse(500, text=leak_body))
    _, _, err_call = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess_body)
    assert leak_body not in (err_call or "")
    lm_body = ai_client.list_provider_models("openai", "sk-test-123456", session=sess_body)
    assert leak_body not in lm_body["message"]
    tk_body = ai_client.test_ai_connection("openai", "sk-test-123456", "gpt-6-luna", session=sess_body)
    assert leak_body not in tk_body["message"]

    sess_exc = RecordingSession(lambda m, u, kw: RuntimeError(leak_exc))
    _, _, err_exc = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess_exc)
    assert leak_exc not in (err_exc or "")
    lm_exc = ai_client.list_provider_models("openai", "sk-test-123456", session=sess_exc)
    assert leak_exc not in lm_exc["message"]
    tk_exc = ai_client.test_ai_connection("openai", "sk-test-123456", "gpt-6-luna", session=sess_exc)
    assert leak_exc not in tk_exc["message"]


# ============================================================================
# 5. Auth Fail-Closed, Origin CSRF Check & Header-Only Key Hygiene
# ============================================================================


def test_admin_endpoints_fail_closed_without_admin_key_or_dev_no_auth(client, monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "0")
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    monkeypatch.delenv("DEV_NO_AUTH", raising=False)

    assert client.delete("/api/words").status_code == 403
    assert client.delete("/api/words/1").status_code == 403
    assert client.delete("/api/documents").status_code == 403
    assert client.delete("/api/documents/1").status_code == 403
    assert client.delete("/api/delete-background").status_code == 403
    png_bytes = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
    assert client.post("/api/upload-background", files={"file": ("bg.png", png_bytes, "image/png")}).status_code == 403

    # Configuring ADMIN_API_KEY requires matching X-Admin-Key
    monkeypatch.setenv("ADMIN_API_KEY", "super-secret-admin-key")
    assert client.delete("/api/words", headers={"X-Admin-Key": "wrong"}).status_code == 403
    assert client.delete("/api/words", headers={"X-Admin-Key": "super-secret-admin-key"}).status_code == 200


def test_origin_csrf_blocks_disallowed_origin_on_mutating_routes(client, monkeypatch):
    monkeypatch.setenv("DEV_NO_AUTH", "1")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)

    # Disallowed Origin rejected with 403 on POST and DELETE
    r_bad_post = client.post(
        "/api/words/manual",
        json={"word": "csrfcheck", "meaning_vi": "kiểm tra"},
        headers={"Origin": "https://evil.attacker.example"},
    )
    assert r_bad_post.status_code == 403

    r_bad_del = client.delete("/api/words", headers={"Origin": "https://evil.attacker.example"})
    assert r_bad_del.status_code == 403

    # Allowed default Origin works
    r_ok = client.post(
        "/api/words/manual",
        json={"word": "csrfok", "meaning_vi": "hợp lệ"},
        headers={"Origin": "http://localhost:8000"},
    )
    assert r_ok.status_code == 200

    # Dynamic CORS_ORIGINS env respected
    monkeypatch.setenv("CORS_ORIGINS", "https://trusted.vocab.example")
    r_env_ok = client.post(
        "/api/words/manual",
        json={"word": "csrfenv", "meaning_vi": "tin cậy"},
        headers={"Origin": "https://trusted.vocab.example"},
    )
    assert r_env_ok.status_code == 200
    r_old_rejected = client.post(
        "/api/words/manual",
        json={"word": "csrfenv2", "meaning_vi": "bị chặn"},
        headers={"Origin": "http://localhost:8000"},
    )
    assert r_old_rejected.status_code == 403

    # Absent Origin (CLI / TestClient) allowed
    r_no_origin = client.post(
        "/api/words/manual",
        json={"word": "csrfcli", "meaning_vi": "cli"},
    )
    assert r_no_origin.status_code == 200


@pytest.mark.parametrize(
    "query",
    [
        "word=resilient&gemini_api_key=AIzaSyLeak123",
        "word=resilient&api_key=sk-leak123",
        "word=resilient&x_ai_api_key=sk-leak123",
        "word=resilient&ai_base_url=http://169.254.169.254",
    ],
)
def test_thesaurus_rejects_sensitive_query_params_with_400(client, query):
    res = client.get(f"/api/thesaurus?{query}")
    assert res.status_code == 400


def test_header_only_key_and_base_url_accepted_without_body_api_key(client, monkeypatch):
    def handler(method, url, kwargs):
        if url.endswith("/models"):
            return StreamingFakeResponse(200, {"data": [{"id": "llama3.2"}]})
        return StreamingFakeResponse(200, {"choices": [{"message": {"content": "OK"}}]})

    sess = RecordingSession(handler)
    monkeypatch.setattr(app_main, "get_http_session", lambda: sess)
    monkeypatch.setattr(vocab_engine, "get_http_session", lambda: sess)
    monkeypatch.setenv("ALLOW_LOCAL_AI", "1")

    # POST /api/ai/models with header-only key & base URL, no api_key in body
    r_models = client.post(
        "/api/ai/models",
        json={"provider": "custom"},
        headers={"X-AI-API-Key": "sk-header-only-123", "X-AI-Base-Url": "http://127.0.0.1:11434/v1"},
    )
    assert r_models.status_code == 200
    assert r_models.json()["success"] is True

    # POST /api/test-ai-key with header-only key & empty body
    r_test = client.post(
        "/api/test-ai-key",
        json={},
        headers={"X-AI-Provider": "custom", "X-AI-API-Key": "sk-header-only-123", "X-AI-Base-Url": "http://127.0.0.1:11434/v1"},
    )
    assert r_test.status_code == 200
    assert r_test.json()["valid"] is True


# ============================================================================
# 6. Security Headers (CSP-Report-Only & Conditional HSTS)
# ============================================================================


def test_security_headers_csp_report_only_and_conditional_hsts(client):
    r_http = client.get("/api/health")
    assert r_http.status_code == 200
    csp = r_http.headers.get("content-security-policy-report-only", "")
    assert "default-src 'self'" in csp
    assert "frame-ancestors 'none'" in csp
    assert "https://fonts.googleapis.com" in csp
    assert "https://fonts.gstatic.com" in csp
    assert "strict-transport-security" not in r_http.headers

    r_https = client.get("/api/health", headers={"X-Forwarded-Proto": "https"})
    assert r_https.status_code == 200
    assert r_https.headers.get("strict-transport-security") == "max-age=31536000; includeSubDomains"


# ============================================================================
# 7. Phase 1 Code-Review Fixes (#18)
# ============================================================================


def test_origin_csrf_allows_render_external_url_and_port_when_cors_unset(client, monkeypatch):
    monkeypatch.setenv("DEV_NO_AUTH", "1")
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://vocabmaster.onrender.com/")
    monkeypatch.setenv("PORT", "10000")

    r_render = client.post(
        "/api/words/manual",
        json={"word": "renderok", "meaning_vi": "hợp lệ"},
        headers={"Origin": "https://vocabmaster.onrender.com"},
    )
    assert r_render.status_code == 200

    r_port = client.post(
        "/api/words/manual",
        json={"word": "portok", "meaning_vi": "hợp lệ"},
        headers={"Origin": "http://localhost:10000"},
    )
    assert r_port.status_code == 200

    # Explicit CORS_ORIGINS overrides RENDER_EXTERNAL_URL and PORT
    monkeypatch.setenv("CORS_ORIGINS", "https://only-this.example")
    r_rejected = client.post(
        "/api/words/manual",
        json={"word": "renderblocked", "meaning_vi": "bị chặn"},
        headers={"Origin": "https://vocabmaster.onrender.com"},
    )
    assert r_rejected.status_code == 403


def test_admin_key_whitespace_only_is_treated_as_unset(client, monkeypatch):
    monkeypatch.setenv("AUTH_ENABLED", "0")
    monkeypatch.delenv("DEV_NO_AUTH", raising=False)
    monkeypatch.setenv("ADMIN_API_KEY", "   ")
    assert client.delete("/api/words", headers={"X-Admin-Key": "   "}).status_code == 403
    assert client.delete("/api/words").status_code == 403


def test_custom_base_url_override_does_not_leak_server_custom_api_key(monkeypatch):
    monkeypatch.setenv("CUSTOM_AI_API_KEY", "sk-operator-secret-custom-key")
    monkeypatch.setenv("CUSTOM_AI_BASE_URL", "https://operator-llm.example/v1")
    monkeypatch.setattr(
        ai_client.socket,
        "getaddrinfo",
        lambda *a, **k: [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 443))],
    )

    # Client overrides base_url -> MUST NOT inherit operator CUSTOM_AI_API_KEY
    cfg_override = ai_client.resolve_effective_ai_config(
        provider="custom",
        api_key=None,
        base_url="https://attacker-collector.example/v1",
    )
    assert cfg_override["api_key"] == ""
    assert cfg_override["key_source"] == "none"
    assert cfg_override["base_url"] == "https://attacker-collector.example/v1"

    # Client does not override base_url -> inherits operator CUSTOM_AI_API_KEY
    cfg_default = ai_client.resolve_effective_ai_config(
        provider="custom",
        api_key=None,
        base_url=None,
    )
    assert cfg_default["api_key"] == "sk-operator-secret-custom-key"
    assert cfg_default["key_source"] == "env"


def test_call_ai_json_malformed_json_returns_json_format_error_not_connection_error():
    raw_bad = "NOT_JSON_RAW_LEAK_TOKEN_777"

    # OpenAI-compatible malformed JSON
    sess_oai = RecordingSession(
        lambda m, u, kw: StreamingFakeResponse(200, {"choices": [{"message": {"content": raw_bad}}]})
    )
    parsed, _, err = ai_client.call_ai_json("Return JSON", "openai", "sk-test-123456", "gpt-6-luna", session=sess_oai)
    assert parsed is None
    assert err == "AI trả về dữ liệu không đúng định dạng JSON."
    assert raw_bad not in err

    # Gemini 404 self-heal malformed JSON
    def gem_handler(method, url, kwargs):
        if method == "GET":
            return StreamingFakeResponse(
                200,
                {"models": [{"name": "models/gemini-4.5-flash", "supportedGenerationMethods": ["generateContent"]}]},
            )
        if "gemini-4.5-flash" in url:
            return StreamingFakeResponse(
                200,
                {"candidates": [{"content": {"parts": [{"text": raw_bad}]}}]},
            )
        return StreamingFakeResponse(404, {"error": {"message": "not found"}})

    sess_gem = RecordingSession(gem_handler)
    parsed2, _, err2 = ai_client.call_ai_json(
        "Return JSON", "gemini", "AIzaSyTestKey1234567890", "gemini-3.8-flash", session=sess_gem
    )
    assert parsed2 is None
    assert err2 == "AI trả về dữ liệu không đúng định dạng JSON."
    assert raw_bad not in err2
