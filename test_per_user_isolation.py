"""Slice 1 TDD Test Suite: Per-User SQLite & Uploads Isolation.

Verifies:
- Strict UID validation (`^[A-Za-z0-9_-]{1,128}$`)
- Path confinement via realpath + commonpath (including symlink escape defense)
- Per-user SQLite routing via ContextVar (`current_user_id`) and fallback to DB_PATH
- Thread-safe lazy 1x init_db() per user DB
- Complete DB isolation across words, documents, reviews, and stats
- Per-user uploads directory routing
- ContextVar propagation across Starlette's run_in_threadpool under concurrency
"""

import asyncio
import os
import threading
import pytest
from starlette.concurrency import run_in_threadpool

import app.database as app_db
import app.main as app_main


class TestUserIdValidationAndConfinement:
    @pytest.mark.parametrize(
        "uid",
        [
            "a",
            "user_123",
            "FirebaseUID-AbC9_xYz",
            "u" * 128,
        ],
    )
    def test_validate_user_id_accepts_safe_uids(self, uid):
        assert app_db.validate_user_id(uid) == uid

    @pytest.mark.parametrize(
        "bad_uid",
        [
            "",
            "   ",
            ".",
            "..",
            "../other",
            "users/other",
            "users\\other",
            "uid\x00evil",
            "user@example.com",
            "uid with spaces",
            "u" * 129,
            None,
            12345,
        ],
    )
    def test_validate_user_id_rejects_unsafe_uids(self, bad_uid):
        with pytest.raises(ValueError):
            app_db.validate_user_id(bad_uid)  # type: ignore[arg-type]

    def test_get_user_data_dir_blocks_symlink_escape(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        outside_dir = tmp_path / "outside"
        users_dir = data_dir / "users"
        users_dir.mkdir(parents=True)
        outside_dir.mkdir(parents=True)

        # Create a symlink inside users/ pointing outside VOCAB_DATA_DIR/users
        escape_link = users_dir / "escaped_uid"
        os.symlink(str(outside_dir), str(escape_link))

        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))
        with pytest.raises(ValueError):
            app_db.get_user_data_dir("escaped_uid")


class TestPerUserDatabaseRouting:
    def test_get_effective_db_path_routes_per_user_and_falls_back_to_db_path(
        self, tmp_path, monkeypatch
    ):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))
        custom_default_db = str(tmp_path / "legacy_monkeypatched.db")
        monkeypatch.setattr(app_db, "DB_PATH", custom_default_db)

        # Default (None) must honor monkeypatched DB_PATH
        assert app_db.get_current_user_id() is None
        assert app_db.get_effective_db_path() == custom_default_db

        # User A routes to <VOCAB_DATA_DIR>/users/user_a/vocab.db
        tok_a = app_db.set_current_user_id("user_a")
        try:
            path_a = app_db.get_effective_db_path()
            assert path_a == os.path.join(
                os.path.realpath(str(data_dir)), "users", "user_a", "vocab.db"
            )
            assert os.path.isfile(path_a)
        finally:
            app_db.reset_current_user_id(tok_a)

        # Restored to None
        assert app_db.get_current_user_id() is None
        assert app_db.get_effective_db_path() == custom_default_db

    def test_lazy_init_db_runs_once_per_user_threadsafe(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))

        init_calls: list[str] = []
        init_calls_lock = threading.Lock()
        real_init_db = app_db.init_db

        def _counting_init_db(db_path=None):
            with init_calls_lock:
                init_calls.append(db_path or app_db.DB_PATH)
            return real_init_db(db_path=db_path)

        monkeypatch.setattr(app_db, "init_db", _counting_init_db)

        barrier = threading.Barrier(10)
        errors: list[Exception] = []

        def _worker():
            tok = app_db.set_current_user_id("concurrent_user")
            try:
                barrier.wait()
                app_db.get_effective_db_path()
                app_db.get_stats()
            except Exception as exc:
                errors.append(exc)
            finally:
                app_db.reset_current_user_id(tok)

        threads = [threading.Thread(target=_worker) for _ in range(10)]
        for t in threads:
            t.start()
        for t in threads:
            t.join()

        assert not errors
        expected_db = os.path.join(
            os.path.realpath(str(data_dir)), "users", "concurrent_user", "vocab.db"
        )
        assert init_calls.count(expected_db) == 1

        # Distinct second user initializes independently once
        tok_b = app_db.set_current_user_id("second_user")
        try:
            app_db.get_effective_db_path()
            app_db.get_effective_db_path()
        finally:
            app_db.reset_current_user_id(tok_b)

        expected_db_b = os.path.join(
            os.path.realpath(str(data_dir)), "users", "second_user", "vocab.db"
        )
        assert init_calls.count(expected_db_b) == 1

    def test_per_user_data_isolation_words_documents_reviews_stats(
        self, tmp_path, monkeypatch
    ):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))

        # User A saves a document, word, and review
        tok_a = app_db.set_current_user_id("alice_01")
        try:
            doc_id = app_db.save_document("alice.txt", "txt", "Alice reading text", 3)
            saved = app_db.save_words(
                doc_id,
                [{"word": "serendipity", "meaning_vi": "sự tình cờ may mắn", "pos": "noun"}],
            )
            assert len(saved) == 1
            app_db.update_srs_review(saved[0]["id"], quality=4, mode="flashcard")
            assert len(app_db.get_all_words()) == 1
            assert len(app_db.get_all_documents()) == 1
            assert app_db.get_stats()["total_words"] == 1
        finally:
            app_db.reset_current_user_id(tok_a)

        # User B starts completely empty and cannot see User A's data
        tok_b = app_db.set_current_user_id("bob_02")
        try:
            assert app_db.get_all_words() == []
            assert app_db.get_all_documents() == []
            assert app_db.get_stats()["total_words"] == 0
            app_db.save_words(
                None,
                [{"word": "ephemeral", "meaning_vi": "phù du", "pos": "adjective"}],
            )
            assert [w["word"] for w in app_db.get_all_words()] == ["ephemeral"]
        finally:
            app_db.reset_current_user_id(tok_b)

        # User A still sees only her own word
        tok_a2 = app_db.set_current_user_id("alice_01")
        try:
            assert [w["word"] for w in app_db.get_all_words()] == ["serendipity"]
        finally:
            app_db.reset_current_user_id(tok_a2)


class TestPerUserUploadsAndThreadpoolContext:
    def test_get_uploads_dir_routes_per_user_and_fallback(self, tmp_path, monkeypatch):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))

        # None -> legacy <VOCAB_DATA_DIR>/uploads
        assert app_db.get_current_user_id() is None
        assert app_main.get_uploads_dir() == os.path.join(str(data_dir), "uploads")

        # User set -> <VOCAB_DATA_DIR>/users/<uid>/uploads
        tok = app_db.set_current_user_id("uid_uploads_99")
        try:
            expected = os.path.join(
                os.path.realpath(str(data_dir)), "users", "uid_uploads_99", "uploads"
            )
            assert app_main.get_uploads_dir() == expected
        finally:
            app_db.reset_current_user_id(tok)

    def test_contextvar_propagates_across_run_in_threadpool_concurrently(
        self, tmp_path, monkeypatch
    ):
        data_dir = tmp_path / "data"
        data_dir.mkdir()
        monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))

        async def _run_user_flow(uid: str, word: str) -> tuple[list[str], str]:
            tok = app_db.set_current_user_id(uid)
            try:
                await run_in_threadpool(
                    app_db.save_words,
                    None,
                    [{"word": word, "meaning_vi": f"nghĩa của {word}", "pos": "noun"}],
                )
                words = await run_in_threadpool(app_db.get_all_words)
                uploads_dir = await run_in_threadpool(app_main.get_uploads_dir)
                return [w["word"] for w in words], uploads_dir
            finally:
                app_db.reset_current_user_id(tok)

        async def _main():
            return await asyncio.gather(
                _run_user_flow("tp_user_alpha", "alphaword"),
                _run_user_flow("tp_user_beta", "betaword"),
            )

        (words_a, uploads_a), (words_b, uploads_b) = asyncio.run(_main())
        assert words_a == ["alphaword"]
        assert words_b == ["betaword"]
        assert uploads_a.endswith(os.path.join("users", "tp_user_alpha", "uploads"))
        assert uploads_b.endswith(os.path.join("users", "tp_user_beta", "uploads"))
