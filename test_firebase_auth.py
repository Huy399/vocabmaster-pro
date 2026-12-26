"""Slice 2 TDD Test Suite: Firebase ID Token Auth, Email Whitelist & Endpoint Isolation.

All tests run 100% offline with mocked Firebase token verification and isolated temp data dirs.
"""

import io
import time
from typing import Any, Dict

import pytest
from fastapi.testclient import TestClient

import app.auth as app_auth
import app.database as app_db
import app.main as app_main


VALID_PNG = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x06\x00\x00\x00\x1f\x15c4\x00\x00\x00\nIDATx\x9cc\x00\x01\x00\x00"
    b"\x05\x00\x01\r\n-\xb4\x00\x00\x00\x00IEND\xaeB`\x82"
)


def _make_claims(
    uid: str = "uid_alice_001",
    email: str = "alice@example.com",
    project_id: str = "vocab-proj-test",
    email_verified: bool = True,
    name: str = "Alice Nguyen",
    picture: str = "https://lh3.googleusercontent.com/a/alice",
    aud: str | None = None,
    iss: str | None = None,
) -> Dict[str, Any]:
    return {
        "sub": uid,
        "user_id": uid,
        "email": email,
        "email_verified": email_verified,
        "name": name,
        "picture": picture,
        "aud": aud if aud is not None else project_id,
        "iss": iss if iss is not None else f"https://securetoken.google.com/{project_id}",
        "exp": int(time.time()) + 3600,
        "iat": int(time.time()) - 10,
    }


@pytest.fixture()
def auth_env(tmp_path, monkeypatch):
    """Configure production-like Firebase auth environment with isolated data dir."""
    data_dir = tmp_path / "auth_data"
    data_dir.mkdir()
    monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))
    monkeypatch.delenv("DEV_NO_AUTH", raising=False)
    monkeypatch.setenv("AUTH_ENABLED", "1")
    monkeypatch.setenv("FIREBASE_PROJECT_ID", "vocab-proj-test")
    monkeypatch.setenv("FIREBASE_API_KEY", "AIzaFakePublicWebKeyForConfigTest001")
    monkeypatch.setenv("FIREBASE_AUTH_DOMAIN", "vocab-proj-test.firebaseapp.com")
    monkeypatch.setenv("FIREBASE_APP_ID", "1:123456:web:abcdef")
    monkeypatch.setenv("ALLOWED_EMAILS", " Alice@Example.com , bob@example.com ")
    monkeypatch.delenv("ADMIN_API_KEY", raising=False)
    app_main._RATE_LIMIT_STORE.clear()

    tokens_map = {
        "token-alice": _make_claims(
            uid="uid_alice_001",
            email="alice@example.com",
            name="Alice Nguyen",
        ),
        "token-bob": _make_claims(
            uid="uid_bob_002",
            email="bob@example.com",
            name="Bob Tran",
        ),
        "token-unlisted": _make_claims(
            uid="uid_eve_999",
            email="eve@attacker.example",
            name="Eve",
        ),
        "token-unverified": _make_claims(
            uid="uid_alice_001",
            email="alice@example.com",
            email_verified=False,
        ),
        "token-wrong-aud": _make_claims(
            uid="uid_alice_001",
            email="alice@example.com",
            aud="other-firebase-project",
        ),
        "token-wrong-iss": _make_claims(
            uid="uid_alice_001",
            email="alice@example.com",
            iss="https://evil.example/vocab-proj-test",
        ),
        "token-bad-sub": _make_claims(
            uid="../escape",
            email="alice@example.com",
        ),
    }

    def _fake_verify_raw(token: str, request: Any, audience: str | None = None, clock_skew_in_seconds: int = 0):
        if token not in tokens_map:
            raise ValueError("Invalid or expired Firebase ID token")
        claims = tokens_map[token]
        if audience is not None and claims.get("aud") != audience:
            raise ValueError("Token has wrong audience")
        return claims

    monkeypatch.setattr(app_auth, "_verify_firebase_jwt_raw", _fake_verify_raw)
    client = TestClient(app_main.app)
    return client, data_dir


class TestAuthConfigAndFailClosed:
    def test_auth_config_public_endpoint_never_exposes_whitelist(self, auth_env):
        client, _ = auth_env
        res = client.get("/api/auth/config")
        assert res.status_code == 200
        body = res.json()
        assert body["auth_required"] is True
        assert body["firebase"]["projectId"] == "vocab-proj-test"
        assert body["firebase"]["apiKey"] == "AIzaFakePublicWebKeyForConfigTest001"
        assert body["firebase"]["authDomain"] == "vocab-proj-test.firebaseapp.com"
        assert body["firebase"]["appId"] == "1:123456:web:abcdef"
        assert "alice@example.com" not in res.text.lower()
        assert "allowed_emails" not in res.text.lower()

    def test_fail_closed_when_project_id_or_allowed_emails_missing_even_with_admin_key(
        self, auth_env, monkeypatch
    ):
        client, _ = auth_env
        monkeypatch.setenv("ADMIN_API_KEY", "some-admin-key")

        # Missing FIREBASE_PROJECT_ID -> 503 fail-closed
        monkeypatch.delenv("FIREBASE_PROJECT_ID", raising=False)
        r1 = client.get("/api/words", headers={"X-Admin-Key": "some-admin-key"})
        assert r1.status_code == 503
        r1_del = client.delete("/api/words", headers={"X-Admin-Key": "some-admin-key"})
        assert r1_del.status_code == 503

        # Restore project ID, blank ALLOWED_EMAILS -> 503 fail-closed
        monkeypatch.setenv("FIREBASE_PROJECT_ID", "vocab-proj-test")
        monkeypatch.setenv("ALLOWED_EMAILS", "   ,  ")
        r2 = client.get(
            "/api/words",
            headers={"Authorization": "Bearer token-alice", "X-Admin-Key": "some-admin-key"},
        )
        assert r2.status_code == 503

    def test_cert_cache_respects_max_age_and_avoids_redundant_fetches(self):
        calls = {"n": 0}

        class _FakeResp:
            status_code = 200
            headers = {"Cache-Control": "public, max-age=300"}
            content = b'{"kid1": "cert"}'
            text = '{"kid1": "cert"}'

        class _FakeBaseSession:
            def get(self, url, **kwargs):
                calls["n"] += 1
                return _FakeResp()

        session = app_auth._CachedCertSession(base_session=_FakeBaseSession())
        r1 = session.get("https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com")
        r2 = session.get("https://www.googleapis.com/robot/v1/metadata/x509/securetoken@system.gserviceaccount.com")
        assert r1.content == b'{"kid1": "cert"}'
        assert r2.content == b'{"kid1": "cert"}'
        assert calls["n"] == 1


class TestTokenAndWhitelistValidation:
    def test_rejects_missing_malformed_forged_tokens_with_401(self, auth_env):
        client, _ = auth_env
        assert client.get("/api/auth/me").status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Basic abc"}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer "}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer forged.jwt.token"}).status_code == 401

    def test_rejects_wrong_audience_wrong_issuer_invalid_sub_and_unverified_email(self, auth_env):
        client, _ = auth_env
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer token-wrong-aud"}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer token-wrong-iss"}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer token-bad-sub"}).status_code == 401
        assert client.get("/api/auth/me", headers={"Authorization": "Bearer token-unverified"}).status_code == 403

    def test_email_whitelist_case_insensitive_and_rejects_unlisted_403(self, auth_env):
        client, _ = auth_env
        r_ok = client.get("/api/auth/me", headers={"Authorization": "Bearer token-alice"})
        assert r_ok.status_code == 200
        body = r_ok.json()
        assert body["uid"] == "uid_alice_001"
        assert body["email"] == "alice@example.com"
        assert body["name"] == "Alice Nguyen"

        r_denied = client.get("/api/auth/me", headers={"Authorization": "Bearer token-unlisted"})
        assert r_denied.status_code == 403


class TestPublicVsProtectedRoutes:
    def test_public_routes_accessible_without_token(self, auth_env):
        client, _ = auth_env
        assert client.get("/").status_code == 200
        assert client.get("/api/health").status_code == 200
        assert client.get("/api/auth/config").status_code == 200
        assert client.get("/static/style.css").status_code == 200
        assert client.get("/static/app.js").status_code == 200

    @pytest.mark.parametrize(
        "method,path",
        [
            ("GET", "/api/auth/me"),
            ("GET", "/api/words"),
            ("GET", "/api/words/due"),
            ("GET", "/api/decks/tree"),
            ("GET", "/api/quiz/trap"),
            ("GET", "/api/stats"),
            ("GET", "/api/documents"),
            ("GET", "/api/translate?word=hello"),
            ("GET", "/api/thesaurus?word=hello"),
            ("GET", "/api/topics/search?q=travel"),
            ("GET", "/api/tts?text=hello"),
            ("GET", "/api/ai/providers"),
            ("GET", "/api/uploads/custom_background.png"),
            ("POST", "/api/words/manual"),
            ("POST", "/api/upload"),
            ("POST", "/api/upload-background"),
            ("DELETE", "/api/delete-background"),
        ],
    )
    def test_all_protected_api_routes_reject_anonymous_401(self, auth_env, method, path):
        client, _ = auth_env
        res = client.request(method, path)
        assert res.status_code == 401, f"{method} {path} returned {res.status_code}"


class TestCrossUserIDORAndPermissions:
    def test_authenticated_user_can_delete_own_data_without_admin_key(self, auth_env):
        client, _ = auth_env
        alice_hdr = {"Authorization": "Bearer token-alice"}

        r_add = client.post(
            "/api/words/manual",
            json={"word": "ubiquitous", "meaning_vi": "phổ biến khắp nơi", "pos": "adjective"},
            headers=alice_hdr,
        )
        assert r_add.status_code == 200
        wid = r_add.json()["word"]["id"]

        assert client.delete(f"/api/words/{wid}", headers=alice_hdr).status_code == 200
        assert client.delete("/api/words", headers=alice_hdr).status_code == 200
        assert client.delete("/api/documents", headers=alice_hdr).status_code == 200
        assert client.delete("/api/delete-background", headers=alice_hdr).status_code == 200

    def test_cross_user_isolation_words_docs_uploads_and_threadpool_upload(self, auth_env):
        client, _ = auth_env
        alice_hdr = {"Authorization": "Bearer token-alice"}
        bob_hdr = {"Authorization": "Bearer token-bob"}

        # Alice uploads a document (exercises run_in_threadpool), adds a word, uploads a background
        doc_bytes = (
            "resilience | noun | /rɪˈzɪl.jəns/ | khả năng phục hồi | Resilience helps you grow.\n"
            "tenacity | noun | /təˈnæs.ə.ti/ | sự kiên trì | Tenacity wins in the end.\n"
        ).encode("utf-8")
        r_up = client.post(
            "/api/upload",
            files={"file": ("alice_notes.txt", io.BytesIO(doc_bytes), "text/plain")},
            headers=alice_hdr,
        )
        assert r_up.status_code == 200
        alice_doc_id = r_up.json()["document_id"]

        r_bg = client.post(
            "/api/upload-background",
            files={"file": ("bg.png", io.BytesIO(VALID_PNG), "image/png")},
            headers=alice_hdr,
        )
        assert r_bg.status_code == 200
        bg_url = r_bg.json()["url"]
        assert bg_url.startswith("/api/uploads/custom_background.png")

        # Alice can fetch her own uploaded background
        r_alice_bg = client.get(bg_url, headers=alice_hdr)
        assert r_alice_bg.status_code == 200
        assert r_alice_bg.content == VALID_PNG

        # Unauthenticated /static/uploads/* MUST be blocked when auth is enabled (including normalized/dot-segment bypasses)
        for leak_path in (
            "/static/uploads/custom_background.png",
            "/static//uploads/custom_background.png",
            "/static/css/../uploads/custom_background.png",
        ):
            r_static_leak = client.get(leak_path)
            assert r_static_leak.status_code in (401, 403, 404), f"{leak_path} returned {r_static_leak.status_code}"

        # Bob sees ZERO of Alice's data across every endpoint
        assert client.get("/api/words", headers=bob_hdr).json()["words"] == []
        assert client.get("/api/documents", headers=bob_hdr).json()["documents"] == []
        assert client.get(f"/api/documents/{alice_doc_id}", headers=bob_hdr).status_code == 404
        assert client.delete(f"/api/documents/{alice_doc_id}", headers=bob_hdr).status_code == 404
        assert client.get("/api/stats", headers=bob_hdr).json()["total_words"] == 0
        assert client.get("/api/uploads/custom_background.png", headers=bob_hdr).status_code == 404

        # Bob deleting all his words/background does NOT affect Alice
        assert client.delete("/api/words", headers=bob_hdr).status_code == 200
        assert client.delete("/api/delete-background", headers=bob_hdr).status_code == 200
        assert len(client.get("/api/words", headers=alice_hdr).json()["words"]) >= 1
        assert client.get(bg_url, headers=alice_hdr).status_code == 200

    def test_uploads_endpoint_blocks_path_traversal(self, auth_env):
        client, _ = auth_env
        alice_hdr = {"Authorization": "Bearer token-alice"}
        for bad in ("../vocab.db", "..%2Fvocab.db", "a\\b.png", "bg.png%00.txt"):
            res = client.get(f"/api/uploads/{bad}", headers=alice_hdr)
            assert res.status_code in (400, 404)


class TestMiddlewareCorsRateLimitAndHeaders:
    def test_401_403_429_and_options_preserve_cors_headers(self, auth_env, monkeypatch):
        client, _ = auth_env
        origin = "http://localhost:8000"

        r_opt = client.options(
            "/api/words",
            headers={"Origin": origin, "Access-Control-Request-Method": "GET"},
        )
        assert r_opt.status_code in (200, 204)
        assert r_opt.headers.get("access-control-allow-origin") == origin

        r_401 = client.get("/api/words", headers={"Origin": origin})
        assert r_401.status_code == 401
        assert r_401.headers.get("access-control-allow-origin") == origin

        r_403 = client.get(
            "/api/words",
            headers={"Origin": origin, "Authorization": "Bearer token-unlisted"},
        )
        assert r_403.status_code == 403
        assert r_403.headers.get("access-control-allow-origin") == origin

        # Trigger 429 on strict endpoint for Alice
        monkeypatch.setattr(app_main, "test_ai_connection", lambda **kw: {"valid": True, "message": "ok"})
        app_main._RATE_LIMIT_STORE.clear()
        for _ in range(app_main._STRICT_RATE_LIMIT):
            r_ok = client.post(
                "/api/test-ai-key",
                json={"provider": "gemini", "api_key": "fake"},
                headers={"Origin": origin, "Authorization": "Bearer token-alice"},
            )
            assert r_ok.status_code == 200

        r_429 = client.post(
            "/api/test-ai-key",
            json={"provider": "gemini", "api_key": "fake"},
            headers={"Origin": origin, "Authorization": "Bearer token-alice"},
        )
        assert r_429.status_code == 429
        assert r_429.headers.get("access-control-allow-origin") == origin

        # Bob on the SAME IP is NOT rate-limited by Alice's bucket!
        r_bob = client.post(
            "/api/test-ai-key",
            json={"provider": "gemini", "api_key": "fake"},
            headers={"Origin": origin, "Authorization": "Bearer token-bob"},
        )
        assert r_bob.status_code == 200

    def test_security_headers_include_coop_and_firebase_csp_and_domain_origin(self, auth_env, monkeypatch):
        client, _ = auth_env
        res = client.get("/")
        assert res.status_code == 200
        assert res.headers.get("cross-origin-opener-policy") == "same-origin-allow-popups"
        csp = res.headers.get("content-security-policy-report-only", "")
        assert "https://www.gstatic.com" in csp
        assert "https://apis.google.com" in csp
        assert "https://accounts.google.com" in csp
        assert "https://identitytoolkit.googleapis.com" in csp
        assert "https://securetoken.googleapis.com" in csp
        assert "https://vocab-proj-test.firebaseapp.com" in csp

        # DOMAIN env var auto-adds https://<DOMAIN> to allowed origins
        monkeypatch.delenv("CORS_ORIGINS", raising=False)
        monkeypatch.setenv("DOMAIN", "myvocab.duckdns.org")
        origins = app_main._resolve_cors_origins()
        assert "https://myvocab.duckdns.org" in origins

    def test_contextvar_always_reset_after_request(self, auth_env):
        client, _ = auth_env
        assert app_db.get_current_user_id() is None
        res = client.get("/api/auth/me", headers={"Authorization": "Bearer token-alice"})
        assert res.status_code == 200
        assert app_db.get_current_user_id() is None
        # Error response (404) also leaves context clean
        res404 = client.get("/api/documents/999999", headers={"Authorization": "Bearer token-alice"})
        assert res404.status_code == 404
        assert app_db.get_current_user_id() is None


class TestFrontendAuthContract:
    """Slice 3 TDD contract tests for Auth Gate, auth.js, authFetch migration, and isolation."""

    def test_auth_js_exists_and_exposes_vocab_auth_api(self):
        import os
        auth_js = os.path.join(app_main.STATIC_DIR, "js", "auth.js")
        assert os.path.isfile(auth_js), "app/static/js/auth.js must exist"
        src = open(auth_js, "r", encoding="utf-8").read()
        for symbol in ("VocabAuth", "authFetch", "signInWithGoogle", "signOut", "onIdTokenChanged", "getIdToken"):
            assert symbol in src, f"Missing {symbol} in auth.js"

    def test_index_html_has_auth_gate_navbar_user_menu_and_auth_script(self):
        import os
        index_html = os.path.join(app_main.STATIC_DIR, "index.html")
        src = open(index_html, "r", encoding="utf-8").read()
        for marker in (
            'id="auth-gate"',
            'id="auth-google-signin-btn"',
            'id="auth-navbar-signin-btn"',
            'id="auth-gate-close-btn"',
            'id="auth-user-menu"',
            'id="auth-signout-btn"',
            "/static/js/auth.js",
            "/api/uploads/",
        ):
            assert marker in src, f"Missing {marker} in index.html"

    def test_app_js_migrates_all_fetch_calls_and_isolates_user_storage_and_blobs(self):
        import os
        import re
        app_js = os.path.join(app_main.STATIC_DIR, "app.js")
        src = open(app_js, "r", encoding="utf-8").read()
        # Zero raw fetch( calls remaining in app.js (all 44 migrated to authFetch)
        raw_fetches = re.findall(r"(?<![A-Za-z0-9_])fetch\(", src)
        assert len(raw_fetches) == 0, f"Found unmigrated raw fetch() calls in app.js: {len(raw_fetches)}"
        auth_fetches = re.findall(r"\bauthFetch\(", src)
        assert len(auth_fetches) >= 44, f"Expected >= 44 authFetch() calls in app.js, found {len(auth_fetches)}"
        # Per-user storage namespacing, AbortFlow fix & Blob URL caching/revocation
        assert "getUserStorageKey" in src
        assert "resetUserSessionState" in src
        assert "abortAsyncFlow(flowName)" in src
        assert "cancelAsyncFlow" not in src
        assert "bgLoadedUrl" in src
        assert "URL.createObjectURL" in src
        assert "URL.revokeObjectURL" in src

    def test_pre_auth_rate_limit_blocks_before_jwt_verify(self, auth_env, monkeypatch):
        client, _ = auth_env
        calls = {"n": 0}

        def _spy_verify(token, request, audience=None, clock_skew_in_seconds=60):
            calls["n"] += 1
            raise ValueError("forged")

        monkeypatch.setattr(app_auth, "_verify_firebase_jwt_raw", _spy_verify)
        monkeypatch.setattr(app_main, "_AUTH_FAIL_RATE_LIMIT", 3)
        app_main._RATE_LIMIT_STORE.clear()

        for _ in range(3):
            r = client.get("/api/words", headers={"Authorization": "Bearer forged.jwt"})
            assert r.status_code in (401, 429)
        assert calls["n"] == 3

        # 4th call must hit 429 immediately WITHOUT invoking _verify_firebase_jwt_raw
        r4 = client.get("/api/words", headers={"Authorization": "Bearer forged.jwt"})
        assert r4.status_code == 429
        assert calls["n"] == 3

    def test_wildcard_allowed_emails_permits_any_verified_google_account(self, auth_env, monkeypatch):
        client, _ = auth_env
        monkeypatch.setenv("ALLOWED_EMAILS", "*")
        # Previously unlisted verified Google user is now allowed
        r_ok = client.get("/api/auth/me", headers={"Authorization": "Bearer token-unlisted"})
        assert r_ok.status_code == 200
        assert r_ok.json()["email"] == "eve@attacker.example"
        # Unverified email is STILL rejected even with wildcard
        r_unverified = client.get("/api/auth/me", headers={"Authorization": "Bearer token-unverified"})
        assert r_unverified.status_code == 403
        # Empty ALLOWED_EMAILS STILL fails closed
        monkeypatch.setenv("ALLOWED_EMAILS", "")
        r_empty = client.get("/api/auth/me", headers={"Authorization": "Bearer token-unlisted"})
        assert r_empty.status_code == 503

