import ast
import importlib.util
import inspect
import logging
import os
import pathlib
import re
import sqlite3
import threading
import time
from collections import OrderedDict

import pytest
from fastapi.testclient import TestClient

import app.database as app_db
import app.main as app_main
import app.offline_full_dict as offline_dict
import app.vocab_engine as vocab_engine


# =====================================================================
# 1. Translation, Caching & Pools (vocab_engine & offline_full_dict)
# =====================================================================


class TestPhase3TranslationCachingAndPools:
    def test_per_provider_circuit_breaker_opens_skips_and_recovers(self, monkeypatch):
        """Per-provider circuit breaker opens after 3 consecutive failures, skips network calls, and recovers after cooldown."""
        vocab_engine.reset_provider_circuits()
        calls = {"gtx": 0, "mymemory": 0}

        class _FailingSession:
            def get(self, url, *args, **kwargs):
                if "translate.googleapis.com" in url:
                    calls["gtx"] += 1
                    raise ConnectionError("gtx down")
                if "mymemory" in url:
                    calls["mymemory"] += 1
                    raise ConnectionError("mymemory down")
                raise ConnectionError("other down")

            def post(self, url, *args, **kwargs):
                if "translate.googleapis.com" in url:
                    calls["gtx"] += 1
                raise ConnectionError("post down")

        monkeypatch.setattr(vocab_engine, "get_http_session", lambda: _FailingSession())
        monkeypatch.setattr(offline_dict, "lookup_full_dict", lambda *a, **kw: None)

        try:
            # 3 failures open gtx and mymemory circuits
            for i in range(3):
                vocab_engine.translate_single_word_robust(f"zzzbreakerword{i}")
            assert calls["gtx"] == 3
            assert calls["mymemory"] == 3
            assert vocab_engine.is_provider_circuit_open("gtx") is True
            assert vocab_engine.is_provider_circuit_open("mymemory") is True
            assert vocab_engine.is_provider_circuit_open("datamuse") is False

            # Next call must skip both gtx and mymemory immediately while open
            vocab_engine.translate_single_word_robust("zzzbreakerword_after")
            assert calls["gtx"] == 3
            assert calls["mymemory"] == 3

            # After cooldown expires, circuit closes and allows retry
            fake_now = time.monotonic() + 120.0
            monkeypatch.setattr(vocab_engine.time, "monotonic", lambda: fake_now)
            assert vocab_engine.is_provider_circuit_open("gtx") is False
            vocab_engine.translate_single_word_robust("zzzbreakerword_recovered")
            assert calls["gtx"] == 4
        finally:
            vocab_engine.reset_provider_circuits()

    def test_translate_chunk_gtx_has_no_duplicate_tier4_or_double_robust_calls(self, monkeypatch):
        """translate_chunk_gtx must not invoke translate_single_word_robust twice per missing word."""
        robust_calls = []

        class _OfflineSession:
            def post(self, *a, **kw):
                raise ConnectionError("offline")

            def get(self, *a, **kw):
                raise ConnectionError("offline")

        monkeypatch.setattr(vocab_engine, "get_http_session", lambda: _OfflineSession())
        monkeypatch.setattr(offline_dict, "lookup_full_dict_bulk", lambda *a, **kw: {})
        monkeypatch.setattr(offline_dict, "lookup_full_dict", lambda *a, **kw: None)
        monkeypatch.setattr(
            vocab_engine,
            "translate_single_word_robust",
            lambda w: (robust_calls.append(w) or None),
        )
        vocab_engine.reset_provider_circuits()
        try:
            vocab_engine.translate_chunk_gtx(["zzznodupword"])
            assert robust_calls.count("zzznodupword") == 1, (
                f"Expected translate_single_word_robust called once, got {robust_calls}"
            )
        finally:
            vocab_engine.reset_provider_circuits()

    def test_sentences_never_sent_to_single_word_endpoints(self, monkeypatch):
        """Multi-word sentences (>3 words or ending in .?!) must NEVER hit MyMemory/OpenDict/single-word dict."""
        called_urls = []

        class _SpySession:
            def get(self, url, *args, **kwargs):
                called_urls.append(("GET", url))
                raise ConnectionError("offline")

            def post(self, url, *args, **kwargs):
                called_urls.append(("POST", url))
                raise ConnectionError("offline")

        dict_calls = []
        monkeypatch.setattr(vocab_engine, "get_http_session", lambda: _SpySession())
        monkeypatch.setattr(
            offline_dict,
            "lookup_full_dict",
            lambda w, *a, **kw: (dict_calls.append(w) or None),
        )
        monkeypatch.setattr(offline_dict, "lookup_full_dict_bulk", lambda *a, **kw: {})
        vocab_engine.reset_provider_circuits()
        try:
            sent = "This is a complete English sentence."
            vocab_engine.translate_single_word_robust(sent)
            assert not any("mymemory" in u or "open-vn-en-dict" in u for _, u in called_urls), (
                f"Sentence was sent to single-word endpoint: {called_urls}"
            )
            assert sent.lower() not in [d.lower() for d in dict_calls]

            # Structured extraction fallback must also not call translate_single_word_robust on sentences
            robust_sent_calls = []
            monkeypatch.setattr(
                vocab_engine,
                "translate_single_word_robust",
                lambda w: (robust_sent_calls.append(w) or None),
            )
            monkeypatch.setattr(vocab_engine, "batch_translate_gtx", lambda words, **kw: {})
            vocab_engine.extract_structured_vocab_entries(
                "alpha | noun | /a/ | thử nghiệm một\n"
                "beta | noun | /b/ | thử nghiệm hai\n"
                "gamma | noun | /g/ | thử nghiệm ba\n"
                "delta | noun | /d/ | thử nghiệm bốn\n"
                "epsilon | noun | /e/ | thử nghiệm năm\n",
                max_words=5,
            )
            assert not robust_sent_calls, (
                f"extract_structured_vocab_entries sent sentences to translate_single_word_robust: {robust_sent_calls}"
            )
        finally:
            vocab_engine.reset_provider_circuits()

    def test_translation_cache_is_bounded_lru_skips_untranslated_and_thesaurus_negative_ttl_and_copy(self, monkeypatch):
        """_TRANSLATION_CACHE is a bounded OrderedDict LRU with (val, exp), skips untranslated fallbacks, and _THESAURUS_CACHE uses <=60s negative TTL + copy-on-read."""
        assert isinstance(vocab_engine._TRANSLATION_CACHE, OrderedDict)

        # Does not cache untranslated/error strings
        vocab_engine._TRANSLATION_CACHE.clear()
        vocab_engine._set_cached_translation("zzzsame", "zzzsame")
        vocab_engine._set_cached_translation("zzzerr", "(Không tìm thấy từ này)")
        assert vocab_engine._get_cached_translation("zzzsame") is None
        assert vocab_engine._get_cached_translation("zzzerr") is None

        # Respects maxsize eviction
        monkeypatch.setattr(vocab_engine, "_TRANSLATION_CACHE_MAX", 5)
        for i in range(8):
            vocab_engine._set_cached_translation(f"word{i}", f"nghĩa {i}")
        assert len(vocab_engine._TRANSLATION_CACHE) == 5
        assert vocab_engine._get_cached_translation("word0") is None
        assert vocab_engine._get_cached_translation("word7") == "nghĩa 7"

        # _THESAURUS_CACHE: negative entry TTL <= 60s and returns copy on read
        vocab_engine._THESAURUS_CACHE.clear()
        base_time = 10000.0
        monkeypatch.setattr(vocab_engine.time, "time", lambda: base_time)
        vocab_engine._set_cached_thesaurus(
            "missing_word::offline",
            {"word": "missing_word", "not_found": True, "meaning_vi": "(Không tìm thấy)", "synonyms": []},
        )
        vocab_engine._set_cached_thesaurus(
            "ok_word::offline",
            {"word": "ok_word", "meaning_vi": "tốt", "synonyms": [{"word": "fine"}]},
        )

        # Copy-on-read protection
        hit = vocab_engine._get_cached_thesaurus("ok_word::offline")
        assert hit is not None
        hit["meaning_vi"] = "MUTATED"
        hit["synonyms"].append({"word": "hacked"})
        hit2 = vocab_engine._get_cached_thesaurus("ok_word::offline")
        assert hit2["meaning_vi"] == "tốt"
        assert len(hit2["synonyms"]) == 1

        # After 61s, negative entry expired, positive entry still valid
        monkeypatch.setattr(vocab_engine.time, "time", lambda: base_time + 61.0)
        assert vocab_engine._get_cached_thesaurus("missing_word::offline") is None
        assert vocab_engine._get_cached_thesaurus("ok_word::offline") is not None

    def test_get_translation_cache_returns_isolated_non_expired_copy(self, monkeypatch):
        """Mutating the dict returned by get_translation_cache() must never mutate _TRANSLATION_CACHE."""
        base_time = 20000.0
        monkeypatch.setattr(vocab_engine.time, "time", lambda: base_time)
        vocab_engine._TRANSLATION_CACHE.clear()
        vocab_engine._set_cached_translation("copycheck", "nghĩa gốc", ttl=300.0)
        vocab_engine._set_cached_translation("shortlived", "sắp hết hạn", ttl=5.0)

        snap = vocab_engine.get_translation_cache()
        assert isinstance(snap, dict)
        assert snap is not vocab_engine._TRANSLATION_CACHE
        assert snap.get("copycheck") == "nghĩa gốc"
        assert snap.get("shortlived") == "sắp hết hạn"

        # Mutate the returned snapshot heavily
        snap["copycheck"] = "MUTATED"
        snap["injected_key"] = "HACKED"
        snap.pop("shortlived", None)

        # Internal cache and subsequent reads stay intact
        assert vocab_engine._get_cached_translation("copycheck") == "nghĩa gốc"
        assert vocab_engine._get_cached_translation("injected_key") is None
        snap2 = vocab_engine.get_translation_cache()
        assert snap2.get("copycheck") == "nghĩa gốc"
        assert "injected_key" not in snap2
        assert snap2.get("shortlived") == "sắp hết hạn"

        # Expired entries are omitted from snapshot
        monkeypatch.setattr(vocab_engine.time, "time", lambda: base_time + 10.0)
        snap3 = vocab_engine.get_translation_cache()
        assert "shortlived" not in snap3
        assert snap3.get("copycheck") == "nghĩa gốc"

    def test_clean_vietnamese_text_does_not_compile_regexes_per_call(self):
        """clean_vietnamese_text AST must not call re.compile inside the function body."""
        src = inspect.getsource(vocab_engine.clean_vietnamese_text)
        tree = ast.parse(src)
        compile_calls = [
            node
            for node in ast.walk(tree)
            if isinstance(node, ast.Call)
            and isinstance(node.func, ast.Attribute)
            and node.func.attr == "compile"
        ]
        assert not compile_calls, "clean_vietnamese_text should use module-level pre-compiled regexes"
        assert vocab_engine.clean_vietnamese_text("Phụnữ vềnhà sựkiện") == "Phụ nữ về nhà sự kiện"

    def test_extract_with_builtin_engine_applies_max_words_before_translating(self, monkeypatch):
        """Uploading a large structured file with max_words=10 must not batch-translate all 60 entries."""
        translated_batches = []
        monkeypatch.setattr(
            vocab_engine,
            "batch_translate_gtx",
            lambda words, **kw: (translated_batches.extend(words) or {w: f"dịch {w}" for w in words}),
        )
        def _alpha_word(n: int) -> str:
            a, b = divmod(n, 26)
            return f"vocab{chr(97 + a)}{chr(97 + b)}word"

        lines = [f"{_alpha_word(i)} | noun | /w/ | nghĩa tiếng Việt {i}" for i in range(60)]
        text = "\n".join(lines)
        results = vocab_engine.extract_with_builtin_engine(text, max_words=10)
        assert len(results) == 10
        assert len(translated_batches) <= 10, (
            f"Expected <= 10 sentences translated for max_words=10, got {len(translated_batches)}"
        )

    def test_process_document_vocabulary_respects_max_words_above_100(self, monkeypatch):
        """process_document_vocabulary must NOT clamp max_words > 100 down to 100."""
        seen_ai_max_words = []

        monkeypatch.setattr(
            vocab_engine,
            "resolve_effective_ai_config",
            lambda **kw: {
                "provider": "gemini",
                "api_key": "fake-key",
                "model": "gemini-2.5-flash",
                "base_url": None,
                "is_configured": True,
                "config_error": None,
                "key_source": "client",
            },
        )

        def _fake_extract_with_ai(text, provider, api_key, model, base_url, max_words):
            seen_ai_max_words.append(max_words)
            items = [{"word": f"item{i}", "meaning_vi": f"nghĩa {i}", "pos": "noun"} for i in range(max_words)]
            return items, model, None

        monkeypatch.setattr(vocab_engine, "extract_with_ai", _fake_extract_with_ai)
        out = vocab_engine.process_document_vocabulary("some long academic text", gemini_api_key="fake-key", max_words=200)
        assert seen_ai_max_words == [200]
        assert len(out) == 200

    def test_shared_executor_and_sqlite_cache_size_8mb(self):
        """vocab_engine uses shared module-level ThreadPoolExecutor (no per-call `with ThreadPoolExecutor`) and offline_full_dict uses -8000 cache_size."""
        ve_src = pathlib.Path(vocab_engine.__file__).read_text(encoding="utf-8")
        assert "with ThreadPoolExecutor(" not in ve_src, "Per-request ThreadPoolExecutor creation should be replaced with a shared pool"

        od_src = pathlib.Path(offline_dict.__file__).read_text(encoding="utf-8")
        assert "PRAGMA cache_size = -8000" in od_src
        assert "PRAGMA cache_size = -64000" not in od_src


# =====================================================================
# 2. Backend Async, SQLite, Enrich & TTS Cache (main.py, database.py)
# =====================================================================


class TestPhase3BackendAsyncDatabaseAndTTS:
    def test_api_health_is_async_and_returns_ok(self):
        assert inspect.iscoroutinefunction(app_main.api_health)
        with TestClient(app_main.app) as client:
            res = client.get("/api/health")
            assert res.status_code == 200
            assert res.json()["status"] == "ok"

    def test_async_routes_offload_blocking_io_via_run_in_threadpool(self):
        """api_search_topics and api_upload_background must offload DB/disk I/O with run_in_threadpool."""
        src_topics = inspect.getsource(app_main.api_search_topics)
        assert "run_in_threadpool(check_words_saved_status" in src_topics

        src_bg = inspect.getsource(app_main.api_upload_background)
        assert "run_in_threadpool(" in src_bg
        assert "open(" not in src_bg

        src_lifespan = inspect.getsource(app_main.lifespan)
        assert "ensure_fts_index" in src_lifespan

    def test_database_pragmas_indexes_and_malformed_exam_refs_guard(self, tmp_path, monkeypatch):
        """get_connection sets synchronous=NORMAL & temp_store=MEMORY; init_db creates required indexes; malformed exam_refs never crashes json_each."""
        db_file = str(tmp_path / "phase3_test.db")
        monkeypatch.setattr(app_db, "DB_PATH", db_file)
        app_db.init_db()

        conn = app_db.get_connection()
        try:
            sync_val = conn.execute("PRAGMA synchronous").fetchone()[0]
            temp_val = conn.execute("PRAGMA temp_store").fetchone()[0]
            assert sync_val == 1  # NORMAL
            assert temp_val == 2  # MEMORY

            indexes = {
                r[0]
                for r in conn.execute("SELECT name FROM sqlite_master WHERE type='index'").fetchall()
            }
            assert "idx_review_logs_mode" in indexes
            assert "idx_words_cross_exam_count" in indexes

            # Insert malformed JSON in exam_refs and synonyms/antonyms directly
            conn.execute(
                "INSERT INTO words (word, meaning_vi, due_date, created_at, exam_refs, synonyms, antonyms) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                ("badjsonword", "nghĩa", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00", "{corrupted", "{bad", "{bad"),
            )
            conn.execute(
                "INSERT INTO words (word, meaning_vi, due_date, created_at, exam_refs, synonyms, antonyms) "
                "VALUES (?, ?, ?, ?, ?, ?, ?)",
                (
                    "goodjsonword",
                    "nghĩa tốt",
                    "2026-01-01T00:00:00+00:00",
                    "2026-01-01T00:00:00+00:00",
                    '[{"deck": "unit-1", "deck_label": "Unit 1", "section": "reading", "section_label": "Reading"}]',
                    '["nice"]',
                    '["bad"]',
                ),
            )
            conn.commit()
        finally:
            conn.close()

        # None of these should raise sqlite3.OperationalError
        words = app_db.get_all_words(deck="unit-1")
        assert [w["word"] for w in words] == ["goodjsonword"]
        assert app_db.count_words(deck="unit-1", section="reading") == 1
        due = app_db.get_due_words(deck="unit-1")
        assert [w["word"] for w in due] == ["goodjsonword"]
        tree = app_db.get_decks_tree()
        assert len(tree["decks"]) == 1
        assert tree["decks"][0]["deck"] == "unit-1"

    def test_get_api_words_drops_duplicate_items_key(self):
        """GET /api/words must return words/count/total without duplicate 'items' key."""
        with TestClient(app_main.app) as client:
            res = client.get("/api/words")
            assert res.status_code == 200
            data = res.json()
            assert "words" in data
            assert "count" in data
            assert "total" in data
            assert "items" not in data

    def test_enrich_thesaurus_concurrency_cap_and_time_budget(self, tmp_path, monkeypatch):
        """POST /api/words/enrich-thesaurus runs concurrently (<=5 active) and stops cleanly with timed_out=True on budget expiry."""
        db_file = str(tmp_path / "enrich_test.db")
        monkeypatch.setattr(app_db, "DB_PATH", db_file)
        app_db.init_db()

        entries = [
            {
                "word": f"enrichword{i}",
                "meaning_vi": f"nghĩa {i}",
                "pos": "noun",
                "exam_refs": [{"deck": "unit-9", "deck_label": "Unit 9", "section": "s1"}],
            }
            for i in range(10)
        ]
        app_db.save_exam_words(None, entries)

        active = 0
        max_active = 0
        lock = threading.Lock()

        def _fake_fetch(word, **kwargs):
            nonlocal active, max_active
            with lock:
                active += 1
                if active > max_active:
                    max_active = active
            try:
                # get_all_words returns ORDER BY id DESC, so idx 7..9 run in the first batch
                idx = int(word.replace("enrichword", ""))
                time.sleep(0.02 if idx >= 7 else 0.4)
                return {
                    "word": word,
                    "synonyms": [{"word": f"syn{idx}"}],
                    "antonyms": [{"word": f"ant{idx}"}],
                }
            finally:
                with lock:
                    active -= 1

        monkeypatch.setattr(app_main, "fetch_thesaurus", _fake_fetch)
        monkeypatch.setattr(app_main, "ENRICH_MAX_CONCURRENCY", 5)
        monkeypatch.setattr(app_main, "ENRICH_TIME_BUDGET_SECONDS", 0.15)

        with TestClient(app_main.app) as client:
            res = client.post("/api/words/enrich-thesaurus", json={"deck": "unit-9", "limit": 10})
        assert res.status_code == 200
        body = res.json()
        assert body["success"] is True
        assert body["timed_out"] is True
        assert body["enriched_count"] >= 1
        assert body["enriched_count"] < 10
        assert max_active <= 5
        assert max_active >= 2

    def test_tts_cache_byte_bounded_and_never_caches_partial_audio(self, monkeypatch):
        """_TTS_CACHE evicts by 25MB byte budget and never caches partial/failed multi-chunk TTS responses."""
        # 1. Byte-bounded eviction
        small_cache = app_main.ByteBoundedLRUCache(max_bytes=1000)
        small_cache["k1"] = b"a" * 400
        small_cache["k2"] = b"b" * 400
        small_cache["k3"] = b"c" * 400
        assert small_cache.total_bytes <= 1000
        assert small_cache.get("k1") is None
        assert small_cache.get("k2") == b"b" * 400
        assert small_cache.get("k3") == b"c" * 400
        assert app_main._TTS_CACHE._max_bytes == 25 * 1024 * 1024

        # 2. Partial chunk failure must NOT be cached
        app_main._TTS_CACHE.clear()
        call_idx = {"n": 0}

        class _PartialResp:
            def __init__(self, status_code, content):
                self.status_code = status_code
                self.content = content

        class _PartialSession:
            def get(self, *args, **kwargs):
                call_idx["n"] += 1
                if call_idx["n"] == 1:
                    return _PartialResp(200, b"X" * 120)
                return _PartialResp(503, b"")

        monkeypatch.setattr(app_main, "get_http_session", lambda: _PartialSession())
        long_text = " ".join(["vocabulary"] * 25)  # > 160 chars => 2 chunks
        with TestClient(app_main.app) as client:
            res = client.get("/api/tts", params={"text": long_text, "lang": "en"})
        assert res.status_code == 502
        assert len(app_main._TTS_CACHE) == 0

    def test_startup_ephemeral_data_dir_warning(self, tmp_path, caplog, monkeypatch):
        """_warn_if_ephemeral_data_dir logs warning when data_dir sits on rootfs '/' in Render/container."""
        mounts_ephemeral = tmp_path / "mounts_ephemeral"
        mounts_ephemeral.write_text("overlay / overlay rw 0 0\nproc /proc proc rw 0 0\n", encoding="utf-8")

        mounts_persistent = tmp_path / "mounts_persistent"
        mounts_persistent.write_text(
            "overlay / overlay rw 0 0\n/dev/vdb /app/data ext4 rw 0 0\n",
            encoding="utf-8",
        )

        monkeypatch.setenv("RENDER", "true")
        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="app.main"):
            warned = app_main._warn_if_ephemeral_data_dir("/app/data", mounts_path=str(mounts_ephemeral))
        assert warned is True
        assert any("not mounted on a persistent disk" in r.message for r in caplog.records)

        caplog.clear()
        with caplog.at_level(logging.WARNING, logger="app.main"):
            warned_ok = app_main._warn_if_ephemeral_data_dir("/app/data", mounts_path=str(mounts_persistent))
        assert warned_ok is False
        assert not caplog.records


# =====================================================================
# 3. Rate Limit Middleware (CORS wrapping, OPTIONS skip, strict tier, cap)
# =====================================================================


class TestPhase3RateLimitMiddleware:
    def test_strict_rate_limit_tier_and_429_has_cors_headers(self, monkeypatch):
        """Strict endpoints enforce <= 30 req/min, OPTIONS is skipped, and 429 includes CORS Allow-Origin."""
        app_main._RATE_LIMIT_STORE.clear()
        monkeypatch.setattr(
            app_main,
            "test_ai_connection",
            lambda **kw: {"ok": True, "provider": "gemini", "message": "ok"},
        )

        with TestClient(app_main.app) as client:
            # OPTIONS preflight never triggers 429 and never consumes strict quota
            for _ in range(5):
                opt = client.options(
                    "/api/test-ai-key",
                    headers={
                        "Origin": "http://localhost:8000",
                        "Access-Control-Request-Method": "POST",
                    },
                )
                assert opt.status_code in (200, 204)

            strict_limit = app_main._STRICT_RATE_LIMIT
            assert 10 <= strict_limit <= 30

            for _ in range(strict_limit):
                r = client.post(
                    "/api/test-ai-key",
                    json={"provider": "gemini", "api_key": "fake"},
                    headers={"Origin": "http://localhost:8000"},
                )
                assert r.status_code == 200

            # Next request must be rate-limited AND include CORS header
            r_429 = client.post(
                "/api/test-ai-key",
                json={"provider": "gemini", "api_key": "fake"},
                headers={"Origin": "http://localhost:8000"},
            )
            assert r_429.status_code == 429
            assert r_429.headers.get("access-control-allow-origin") == "http://localhost:8000"

    def test_rate_limit_store_is_bounded_by_max_keys(self, monkeypatch):
        """_RATE_LIMIT_STORE caps total keys under IP flooding."""
        app_main._RATE_LIMIT_STORE.clear()
        monkeypatch.setattr(app_main, "MAX_RATE_LIMIT_KEYS", 20)
        now = time.time()
        for i in range(50):
            app_main._record_rate_limit_hit(f"10.0.0.{i}:default", now, max_reqs=100)
        assert len(app_main._RATE_LIMIT_STORE) <= 20

    def test_classify_rate_limit_normalizes_trailing_slash_and_cors_filters_render_placeholder(self, monkeypatch):
        """Trailing slashes cannot bypass strict rate limit, and literal Render placeholder in CORS_ORIGINS falls back cleanly."""
        assert app_main._classify_rate_limit("/api/upload/") == ("upload", app_main._STRICT_RATE_LIMIT)
        assert app_main._classify_rate_limit("/api/test-ai-key/") == ("ai_key_test", app_main._STRICT_RATE_LIMIT)
        assert app_main._classify_rate_limit("/api/tts/") == ("medium", 180)

        monkeypatch.setenv("CORS_ORIGINS", "https://<service>.onrender.com")
        monkeypatch.setenv("RENDER_EXTERNAL_URL", "https://my-vocab.onrender.com")
        origins = app_main._resolve_cors_origins()
        assert "https://my-vocab.onrender.com" in origins
        assert "https://<service>.onrender.com" not in origins
        assert "http://localhost:8000" in origins

        # Mixed real origin + placeholder keeps real origin and substitutes RENDER_EXTERNAL_URL
        monkeypatch.setenv("CORS_ORIGINS", "https://custom.example.com, https://<service>.onrender.com")
        mixed = app_main._resolve_cors_origins()
        assert mixed == ["https://custom.example.com", "https://my-vocab.onrender.com"]


# =====================================================================
# 4. Frontend CSS Minifier & Bundle Integrity
# =====================================================================


class TestPhase3CssBundleMinifier:
    def test_minify_css_preserves_pseudo_classes_and_bundle_is_clean(self):
        """minify_css preserves :not(...) selectors while keeping @media not (...), and built bundle has 0 broken pseudos / 0 dup keyframes."""
        root = pathlib.Path(__file__).resolve().parent
        spec = importlib.util.spec_from_file_location(
            "build_uiverse_bundle", root / "tools" / "build_uiverse_bundle.py"
        )
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)

        sample = (
            "body:not(.has-custom-bg) { color: red; }\n"
            ".btn:hover:not(:disabled) { opacity: 1; }\n"
            "@media not (color) { .x { display: none; } }\n"
        )
        minified = mod.minify_css(sample)
        assert ":not(.has-custom-bg)" in minified
        assert ":hover:not(:disabled)" in minified
        assert ":not (" not in minified
        assert "@media not (color)" in minified

        bundle_path = root / "app" / "static" / "css" / "uiverse-bundle.min.css"
        css = bundle_path.read_text(encoding="utf-8")
        assert ":not (" not in css
        assert not re.findall(r":[a-z-]+\s+\(", css)
        kf_names = re.findall(r"@keyframes\s+([A-Za-z0-9_-]+)", css)
        assert len(kf_names) == len(set(kf_names)), "Duplicate @keyframes found in uiverse-bundle.min.css"
