"""Tests for Hugging Face Dataset persistent per-user SQLite & uploads sync."""

import os
import shutil
import sqlite3
from pathlib import Path

import pytest

import app.database as app_db
import app.hf_sync as hf_sync
import app.main as app_main


@pytest.fixture
def hf_env(tmp_path, monkeypatch):
    data_dir = tmp_path / "data"
    data_dir.mkdir()
    monkeypatch.setenv("VOCAB_DATA_DIR", str(data_dir))
    monkeypatch.setenv("HF_DATA_REPO", "tester/vocabmaster-data")
    monkeypatch.setenv("HF_TOKEN", "hf_fake_test_token")
    app_db._INITIALIZED_USER_DBS.clear()
    with hf_sync._STATE_LOCK:
        hf_sync._DIRTY_UIDS.clear()
    yield data_dir
    with hf_sync._STATE_LOCK:
        hf_sync._DIRTY_UIDS.clear()


def test_hf_sync_noop_when_unconfigured(monkeypatch):
    monkeypatch.delenv("HF_DATA_REPO", raising=False)
    monkeypatch.delenv("HF_TOKEN", raising=False)
    assert hf_sync.is_hf_sync_enabled() is False
    hf_sync.mark_user_dirty("user_alice")
    assert hf_sync.flush_dirty_users() is False
    assert hf_sync.restore_from_hf() == 0


def test_flush_dirty_users_takes_wal_safe_backup_and_uploads(hf_env, monkeypatch):
    captured = {}

    def _fake_upload(repo_id, token, folder_path, delete_patterns, commit_message):
        captured["repo_id"] = repo_id
        captured["delete_patterns"] = list(delete_patterns)
        staged_db = Path(folder_path) / "users" / "user_alice" / "vocab.db"
        staged_bg = Path(folder_path) / "users" / "user_alice" / "uploads" / "custom_background.png"
        assert staged_db.is_file()
        assert staged_bg.is_file()
        assert staged_bg.read_bytes() == b"\x89PNG\r\n\x1a\nTEST"
        # Verify WAL-safe snapshot is readable & has the committed word
        conn = sqlite3.connect(str(staged_db))
        try:
            assert conn.execute("PRAGMA integrity_check;").fetchone()[0] == "ok"
            words = [r[0] for r in conn.execute("SELECT word FROM words;").fetchall()]
            captured["words"] = words
        finally:
            conn.close()

    monkeypatch.setattr(hf_sync, "_upload_dataset_folder", _fake_upload)

    # Write a word via normal app.database context (auto-marks user_alice dirty)
    tok = app_db.set_current_user_id("user_alice")
    try:
        app_db.save_words(None, [{"word": "perseverance", "meaning_vi": "sự kiên trì"}])
        uploads_dir = Path(app_db.get_user_data_dir("user_alice")) / "uploads"
        uploads_dir.mkdir(exist_ok=True)
        (uploads_dir / "custom_background.png").write_bytes(b"\x89PNG\r\n\x1a\nTEST")
    finally:
        app_db.reset_current_user_id(tok)

    assert hf_sync.flush_dirty_users() is True
    assert captured["repo_id"] == "tester/vocabmaster-data"
    assert captured["words"] == ["perseverance"]
    assert captured["delete_patterns"] == ["users/user_alice/uploads/*"]
    # Second flush with no new writes is a no-op
    assert hf_sync.flush_dirty_users() is False


def test_flush_requeues_dirty_users_on_transient_error(hf_env, monkeypatch):
    calls = {"n": 0}

    def _flaky_upload(**kwargs):
        calls["n"] += 1
        if calls["n"] == 1:
            raise RuntimeError("transient 503")

    monkeypatch.setattr(hf_sync, "_upload_dataset_folder", _flaky_upload)

    tok = app_db.set_current_user_id("user_bob")
    try:
        app_db.save_words(None, [{"word": "tenacity", "meaning_vi": "sự bền bỉ"}])
    finally:
        app_db.reset_current_user_id(tok)

    assert hf_sync.flush_dirty_users() is False
    # Retry succeeds because user_bob was re-queued
    assert hf_sync.flush_dirty_users() is True
    assert calls["n"] == 2


def test_restore_from_hf_restores_valid_users_and_skips_unsafe_or_corrupt(hf_env, monkeypatch):
    def _fake_download(repo_id, token, local_dir):
        # 1. Valid user_alice with real SQLite DB + upload
        alice_dir = Path(local_dir) / "users" / "user_alice"
        (alice_dir / "uploads").mkdir(parents=True)
        (alice_dir / "uploads" / "custom_background.png").write_bytes(b"\x89PNG\r\n\x1a\nOK")
        db_file = alice_dir / "vocab.db"
        conn = sqlite3.connect(str(db_file))
        conn.execute("CREATE TABLE words (id INTEGER PRIMARY KEY, word TEXT);")
        conn.execute("INSERT INTO words (word) VALUES ('eloquent');")
        conn.commit()
        conn.close()

        # 2. Corrupt user DB (should be skipped)
        bad_dir = Path(local_dir) / "users" / "user_corrupt"
        bad_dir.mkdir(parents=True)
        (bad_dir / "vocab.db").write_bytes(b"NOT_A_SQLITE_DB")

        # 3. Unsafe UID directory name (should be skipped)
        weird_dir = Path(local_dir) / "users" / "bad..uid"
        weird_dir.mkdir(parents=True)
        (weird_dir / "vocab.db").write_bytes(b"ignored")

    monkeypatch.setattr(hf_sync, "_download_dataset_snapshot", _fake_download)

    count = hf_sync.restore_from_hf()
    assert count == 1

    restored_db = hf_env / "users" / "user_alice" / "vocab.db"
    restored_bg = hf_env / "users" / "user_alice" / "uploads" / "custom_background.png"
    assert restored_db.is_file()
    assert restored_bg.read_bytes() == b"\x89PNG\r\n\x1a\nOK"
    assert not (hf_env / "users" / "user_corrupt" / "vocab.db").exists()


def test_space_host_auto_allowed_in_cors_origins(monkeypatch):
    monkeypatch.delenv("CORS_ORIGINS", raising=False)
    monkeypatch.delenv("DOMAIN", raising=False)
    monkeypatch.setenv("SPACE_HOST", "huy399-vocabmaster-pro.hf.space")
    origins = app_main._resolve_cors_origins()
    assert "https://huy399-vocabmaster-pro.hf.space" in origins
