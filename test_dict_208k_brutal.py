import os
import random
import re
import sqlite3
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi.testclient import TestClient

from app.main import app, _TRANSLATE_CACHE
from app.offline_full_dict import (
    VN_CHAR_REGEX,
    _cached_lookup,
    lookup_full_dict,
    lookup_full_dict_bulk,
)
from app.vocab_engine import translate_single_word_robust

DICT_DB_PATH = os.path.join(os.path.dirname(__file__), "app", "dict_av.db")
VALID_WORD_RE = re.compile(r"^[a-zA-Z][a-zA-Z\s\-']+$")
ORIG_VN_WORD_RE = re.compile(r"^[a-zA-Z]{3,}$")
BARE_POS_LEAKS = {"danh từ", "động từ", "tính từ", "trạng từ", "từ vựng"}
HTML_TAG_RE = re.compile(r"</?[a-zA-Z][^>]*>")


def _open_ro_conn():
    return sqlite3.connect(f"file:{DICT_DB_PATH}?mode=ro", uri=True)


class TestDict208kIntegrity:
    def test_total_row_count_and_index_plan(self):
        conn = _open_ro_conn()
        try:
            total = conn.execute("SELECT COUNT(*) FROM av").fetchone()[0]
            assert total == 208867, f"Expected 208867 rows, got {total}"

            indexes = [
                r[0]
                for r in conn.execute(
                    "SELECT name FROM sqlite_master WHERE type='index' AND tbl_name='av'"
                ).fetchall()
            ]
            assert "idx_av_word_lower" in indexes

            plan_rows = conn.execute(
                "EXPLAIN QUERY PLAN SELECT word, pronounce, description, html "
                "FROM av WHERE word = 'floccinaucinihilipilification' COLLATE NOCASE "
                "ORDER BY length(html) DESC LIMIT 1"
            ).fetchall()
            plan_text = " ".join(str(r) for r in plan_rows)
            assert "idx_av_word_lower" in plan_text, f"Query plan did not use index: {plan_text}"
            assert "SCAN av" not in plan_text, f"Full table scan detected: {plan_text}"
        finally:
            conn.close()

    def test_new_100k_rows_cleanliness_and_uniqueness(self):
        conn = _open_ro_conn()
        try:
            new_count = conn.execute("SELECT COUNT(*) FROM av WHERE id > 108867").fetchone()[0]
            assert new_count == 100000, f"Expected 100000 new rows, got {new_count}"

            bad_nulls = conn.execute(
                "SELECT COUNT(*) FROM av WHERE id > 108867 AND ("
                "word IS NULL OR trim(word) = '' OR "
                "description IS NULL OR trim(description) = '' OR "
                "html IS NULL OR trim(html) = '')"
            ).fetchone()[0]
            assert bad_nulls == 0

            dup_new = conn.execute(
                "SELECT COUNT(*) FROM ("
                "SELECT LOWER(word) AS lw FROM av WHERE id > 108867 GROUP BY lw HAVING COUNT(*) > 1"
                ")"
            ).fetchone()[0]
            assert dup_new == 0

            bad_h2 = conn.execute(
                "SELECT COUNT(*) FROM av WHERE id > 108867 AND ("
                "html LIKE '%<h2>danh từ</h2>%' OR "
                "html LIKE '%<h2>động từ</h2>%' OR "
                "html LIKE '%<h2>tính từ</h2>%' OR "
                "html LIKE '%<h2>trạng từ</h2>%' OR "
                "html LIKE '%<h2>từ vựng</h2>%')"
            ).fetchone()[0]
            assert bad_h2 == 0

            ctrl_count = 0
            for (w,) in conn.execute("SELECT word FROM av WHERE id > 108867"):
                if any(ord(c) < 32 for c in w):
                    ctrl_count += 1
            assert ctrl_count == 0
        finally:
            conn.close()


class TestBrutalSamplingParser:
    def test_sample_1000_new_words_parse_cleanly(self):
        conn = _open_ro_conn()
        try:
            candidates = [
                w
                for (w,) in conn.execute("SELECT word FROM av WHERE id > 108867").fetchall()
                if len(w.strip()) >= 2 and VALID_WORD_RE.match(w.strip())
            ]
        finally:
            conn.close()

        assert len(candidates) >= 1000
        sample = random.Random(42).sample(candidates, 1000)

        failures = []
        for w in sample:
            res = lookup_full_dict(w)
            if not res:
                failures.append((w, "lookup returned None"))
                continue
            meaning = (res.get("meaning_vi") or "").strip()
            if not meaning:
                failures.append((w, "empty meaning_vi"))
            elif meaning.lower() in BARE_POS_LEAKS:
                failures.append((w, f"bare POS leaked: {meaning}"))
            elif HTML_TAG_RE.search(meaning):
                failures.append((w, f"HTML tag leaked: {meaning}"))
            if not res.get("pos"):
                failures.append((w, "empty pos"))
            ipa = res.get("ipa") or ""
            if not (ipa.startswith("/") and ipa.endswith("/")):
                failures.append((w, f"malformed ipa: {ipa}"))

        assert not failures, f"Sample failures ({len(failures)}/1000): {failures[:10]}"

    def test_sample_100_original_words_keep_vietnamese(self):
        conn = _open_ro_conn()
        try:
            orig_candidates = [
                w
                for (w, desc) in conn.execute(
                    "SELECT word, description FROM av WHERE id <= 108867"
                ).fetchall()
                if ORIG_VN_WORD_RE.match(w.strip())
                and desc
                and ":" in desc
                and VN_CHAR_REGEX.search(re.sub(r"^\s*(?:\([^)]*\)\s*)+", "", desc.split(":", 1)[1]))
            ]
        finally:
            conn.close()

        assert len(orig_candidates) >= 100
        sample = random.Random(42).sample(orig_candidates, 100)

        failures = []
        for w in sample:
            res = lookup_full_dict(w)
            if not res or not VN_CHAR_REGEX.search(res.get("meaning_vi") or ""):
                failures.append((w, res))

        assert not failures, f"Original VN words failed ({len(failures)}/100): {failures[:5]}"


class TestInflectionShadowingGauntlet:
    INFLECTED_WORDS = [
        "analyzing", "analyzed", "stopped", "stopping", "faster", "fastest",
        "strongest", "provides", "provided", "providing", "happier", "happiest",
        "studies", "studied", "running", "better", "children", "criteria",
        "phenomena", "mice", "meticulously", "seamlessly", "boxes", "carried",
        "tries", "bigger", "biggest", "written", "spoken", "driving",
    ]

    def test_single_and_bulk_prefer_vietnamese_over_wiktionary_form_of(self):
        assert len(self.INFLECTED_WORDS) == 30
        for w in self.INFLECTED_WORDS:
            res = lookup_full_dict(w)
            assert res is not None, f"lookup_full_dict('{w}') returned None"
            assert VN_CHAR_REGEX.search(res.get("meaning_vi") or ""), (
                f"lookup_full_dict('{w}') lost Vietnamese meaning: {res.get('meaning_vi')}"
            )

        bulk = lookup_full_dict_bulk(self.INFLECTED_WORDS)
        for w in self.INFLECTED_WORDS:
            assert w in bulk, f"lookup_full_dict_bulk missing '{w}'"
            assert VN_CHAR_REGEX.search(bulk[w].get("meaning_vi") or ""), (
                f"lookup_full_dict_bulk('{w}') lost Vietnamese meaning: {bulk[w].get('meaning_vi')}"
            )


class TestOfflineAndOnlineFallbackContract:
    TARGET_WORD = "floccinaucinihilipilification"
    TARGET_IPA = "/ˌflɒksɪˌnɔːsɪˌnɪhɪlɪˌpɪlɪfɪˈkeɪʃn/"

    def test_offline_outage_falls_back_to_wiktionary_gloss(self, monkeypatch):
        with _TRANSLATE_CACHE._lock:
            _TRANSLATE_CACHE._cache.pop(self.TARGET_WORD, None)

        def _boom():
            raise ConnectionError("Simulated offline outage")

        monkeypatch.setattr("app.vocab_engine.get_http_session", _boom)
        robust = translate_single_word_robust(self.TARGET_WORD)
        assert robust and robust.lower() != self.TARGET_WORD
        assert "unimportant" in robust.lower()

        monkeypatch.setattr("app.main.translate_text_gtx_single", lambda *a, **kw: "")
        with TestClient(app) as client:
            resp = client.get(f"/api/translate?word={self.TARGET_WORD}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "offline_dict_108k"
        assert data["ipa"] == self.TARGET_IPA
        assert not data.get("untranslated")
        assert "unimportant" in data["meaning_vi"].lower()

    def test_online_translation_enriches_with_wiktionary_ipa_and_pos(self, monkeypatch):
        with _TRANSLATE_CACHE._lock:
            _TRANSLATE_CACHE._cache.pop(self.TARGET_WORD, None)
        monkeypatch.setattr(
            "app.main.translate_text_gtx_single",
            lambda *a, **kw: "thói coi nhẹ mọi thứ",
        )
        with TestClient(app) as client:
            resp = client.get(f"/api/translate?word={self.TARGET_WORD}")
        assert resp.status_code == 200
        data = resp.json()
        assert data["source"] == "translator_engine"
        assert "coi nhẹ" in data["meaning_vi"].lower()
        assert data["pos"] == "noun"
        assert data["ipa"] == self.TARGET_IPA


class TestAdversarialConcurrencyAndLatency:
    ADVERSARIAL_INPUTS = [
        "' OR 1=1 --",
        "; DROP TABLE av; --",
        "<script>alert(1)</script>",
        "test\x00word",
        "a" * 10000,
        "🚀🔥",
        "tiếng việt",
        "---",
        "'''",
        "",
        "   ",
    ]

    def test_adversarial_inputs_safe_and_db_intact(self):
        for bad in self.ADVERSARIAL_INPUTS:
            assert lookup_full_dict(bad) is None, f"Expected None for {bad!r}"

        assert lookup_full_dict_bulk(self.ADVERSARIAL_INPUTS) == {}

        conn = _open_ro_conn()
        try:
            assert conn.execute("SELECT COUNT(*) FROM av").fetchone()[0] == 208867
        finally:
            conn.close()

    def test_multithreaded_lookup_stress(self):
        probes = [
            "meticulous",
            "ubiquitous",
            "floccinaucinihilipilification",
            "rain cats and dogs",
            "analyzing",
            "stopped",
            "nonexistentxyzword123",
            "GNU FDL",
        ]

        def _worker(seed: int):
            rng = random.Random(seed)
            for _ in range(200):
                w = rng.choice(probes)
                res = lookup_full_dict(w)
                if w == "nonexistentxyzword123":
                    assert res is None
                else:
                    assert res is not None and res.get("meaning_vi")
            return True

        with ThreadPoolExecutor(max_workers=8) as pool:
            results = list(pool.map(_worker, range(8)))
        assert all(results)

    def test_uncached_single_and_bulk_latency_sla(self):
        conn = _open_ro_conn()
        try:
            orig_words = [
                w
                for (w,) in conn.execute(
                    "SELECT word FROM av WHERE id <= 108867 LIMIT 400"
                ).fetchall()
                if len(w.strip()) >= 2 and VALID_WORD_RE.match(w.strip())
            ][:250]
            new_words = [
                w
                for (w,) in conn.execute(
                    "SELECT word FROM av WHERE id > 108867 LIMIT 400"
                ).fetchall()
                if len(w.strip()) >= 2 and VALID_WORD_RE.match(w.strip())
            ][:250]
        finally:
            conn.close()

        assert len(orig_words) == 250 and len(new_words) == 250
        mixed_500 = orig_words + new_words

        _cached_lookup.cache_clear()
        t0 = time.perf_counter()
        for w in mixed_500:
            res = lookup_full_dict(w)
            assert res is not None
        single_elapsed = time.perf_counter() - t0
        assert single_elapsed < 1.0, f"500 uncached lookups too slow: {single_elapsed:.3f}s"

        bulk_300 = orig_words[:150] + new_words[:150]
        t1 = time.perf_counter()
        bulk_res = lookup_full_dict_bulk(bulk_300)
        bulk_elapsed = time.perf_counter() - t1
        assert len(bulk_res) == len(set(bulk_300))
        assert bulk_elapsed < 0.5, f"300-word bulk lookup too slow: {bulk_elapsed:.3f}s"
