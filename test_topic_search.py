import os
import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

from app.database import init_db
from app.main import app
from app.offline_full_dict import VN_CHAR_REGEX
from app.vocab_engine import _TOPIC_SEARCH_CACHE, search_topic_vocabulary

DICT_DB_PATH = os.path.join(os.path.dirname(__file__), "app", "dict_av.db")


@pytest.fixture(autouse=True)
def _clear_topic_cache():
    _TOPIC_SEARCH_CACHE.clear()
    init_db()
    yield
    _TOPIC_SEARCH_CACHE.clear()


class TestTopicSearchAPI:
    @pytest.mark.parametrize("topic", ["môi trường", "kinh tế", "y học"])
    def test_vietnamese_topics_return_relevant_vocab(self, topic):
        with TestClient(app) as client:
            res = client.get("/api/topics/search", params={"q": topic, "limit": 20})
        assert res.status_code == 200
        data = res.json()
        assert data["total"] > 0
        assert len(data["items"]) > 0
        assert data["resolved_en"]
        for it in data["items"]:
            assert it["word"]
            assert it["meaning_vi"]
            assert it["pos"]
            assert "is_saved" in it

    @pytest.mark.parametrize("topic", ["finance", "travel"])
    def test_english_topics_return_relevant_vocab(self, topic):
        with TestClient(app) as client:
            res = client.get("/api/topics/search", params={"q": topic, "limit": 25})
        assert res.status_code == 200
        data = res.json()
        assert data["total"] > 0
        words_lower = {it["word"].lower() for it in data["items"]}
        assert any(VN_CHAR_REGEX.search(it["meaning_vi"]) for it in data["items"])
        assert len(words_lower) == len(data["items"])

    @pytest.mark.parametrize("topic", ["phỏng vấn xin việc", "job interview"])
    def test_freeform_multiword_topics(self, topic):
        with TestClient(app) as client:
            res = client.get("/api/topics/search", params={"q": topic, "limit": 20})
        assert res.status_code == 200
        data = res.json()
        assert data["total"] > 0

    def test_pos_and_cefr_filters(self):
        with TestClient(app) as client:
            res_noun = client.get(
                "/api/topics/search",
                params={"q": "environment", "pos": "noun", "cefr_only": "true", "limit": 20},
            )
        assert res_noun.status_code == 200
        data = res_noun.json()
        assert data["total"] > 0
        for it in data["items"]:
            assert it["pos"] == "noun"
            assert it["cefr_level"]

    def test_offline_mode_fallback_and_latency(self, monkeypatch):
        def _offline():
            raise ConnectionError("Simulated offline outage")

        monkeypatch.setattr("app.vocab_engine.get_http_session", _offline)

        t0 = time.perf_counter()
        res = search_topic_vocabulary("môi trường", limit=20)
        elapsed = time.perf_counter() - t0

        assert res["mode"] == "offline"
        assert res["total"] > 0
        assert elapsed < 0.5, f"Offline topic search too slow: {elapsed:.3f}s"

    def test_adversarial_fts5_injection_safe(self):
        adversarial = [
            "'OR \"\" * () NEAR/ ; DROP TABLE av;",
            "\"\"\"\" AND NOT OR NEAR",
            "***((()))^^^",
        ]
        with TestClient(app) as client:
            for q in adversarial:
                res = client.get("/api/topics/search", params={"q": q, "limit": 10})
                assert res.status_code in (200, 400, 422)

        conn = sqlite3.connect(f"file:{DICT_DB_PATH}?mode=ro", uri=True)
        try:
            assert conn.execute("SELECT COUNT(*) FROM av").fetchone()[0] == 208867
        finally:
            conn.close()

    def test_ui_contains_topic_search_controls(self):
        base = os.path.dirname(__file__)
        with open(os.path.join(base, "app", "static", "index.html"), encoding="utf-8") as f:
            html_src = f.read()
        with open(os.path.join(base, "app", "static", "app.js"), encoding="utf-8") as f:
            js_src = f.read()

        for marker in [
            "tab-btn-topics",
            "pane-topics",
            "topic-search-input",
            "topic-pos-filter",
            "topic-cefr-only",
            "topic-save-selected-btn",
            "topic-results-list",
        ]:
            assert marker in html_src, f"Missing UI element {marker}"

        for fn in [
            "switchTab('topics')",
            "executeTopicSearch",
            "saveSelectedTopicWords",
            "/api/topics/search",
        ]:
            assert fn in (html_src + js_src), f"Missing JS handler {fn}"
