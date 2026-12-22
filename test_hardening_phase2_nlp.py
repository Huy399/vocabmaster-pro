import ast
import logging
import pathlib
import sqlite3

import pytest

import app.offline_full_dict as offline_dict
import app.vocab_engine as vocab_engine
import import_wiktionary_100k as wiki_importer


def _make_memory_av_db(rows):
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE av (id INTEGER PRIMARY KEY AUTOINCREMENT, word TEXT, html TEXT, description TEXT, pronounce TEXT)"
    )
    conn.executemany(
        "INSERT INTO av (word, html, description, pronounce) VALUES (?, ?, ?, ?)",
        rows,
    )
    conn.commit()
    return conn


# =====================================================================
# 1. app/offline_full_dict.py & import_wiktionary_100k.py
# =====================================================================


class TestOfflineFullDictHardening:
    def test_suffix_pos_heuristic_does_not_overwrite_detected_pos(self):
        """Suffix POS heuristic (-ly/-ed/-ing/-er/-est) must ONLY run when pos == 'vocabulary'."""
        pos_friendly, _ = offline_dict._clean_definition(
            "tính từ: thân thiện",
            "<h1>friendly</h1><h2>tính từ</h2><ul><li>thân thiện</li></ul>",
            "friendly",
            current_word="friendly",
        )
        assert pos_friendly == "adjective"

        pos_teacher, _ = offline_dict._clean_definition(
            "danh từ: giáo viên",
            "<h1>teacher</h1><h2>danh từ</h2><ul><li>giáo viên</li></ul>",
            "teacher",
            current_word="teacher",
        )
        assert pos_teacher == "noun"

        pos_bed, _ = offline_dict._clean_definition(
            "danh từ: cái giường",
            "<h1>bed</h1><h2>danh từ</h2><ul><li>cái giường</li></ul>",
            "bed",
            current_word="bed",
        )
        assert pos_bed == "noun"

        pos_morning, _ = offline_dict._clean_definition(
            "danh từ: buổi sáng",
            "<h1>morning</h1><h2>danh từ</h2><ul><li>buổi sáng</li></ul>",
            "morning",
            current_word="morning",
        )
        assert pos_morning == "noun"

        # Still applies when POS is genuinely undetected ('vocabulary')
        pos_unknown_ly, _ = offline_dict._clean_definition(
            "một cách nhanh chóng",
            "",
            "swiftly",
            current_word="swiftly",
        )
        assert pos_unknown_ly == "adverb"

    def test_er_est_handling_unified_between_single_and_bulk(self):
        """Single and bulk lookups must produce identical POS and comparative/superlative meaning."""
        for word in ("faster", "fastest", "bigger", "biggest", "stronger", "strongest"):
            offline_dict._cached_lookup.cache_clear()
            single = offline_dict.lookup_full_dict(word)
            bulk = offline_dict.lookup_full_dict_bulk([word]).get(word)
            assert single is not None and bulk is not None
            assert single["pos"] == bulk["pos"] == "adjective"
            assert single["meaning_vi"] == bulk["meaning_vi"], (
                f"Divergence for {word!r}: single={single['meaning_vi']!r} vs bulk={bulk['meaning_vi']!r}"
            )
            expected_deg = "nhất" if word.endswith("est") else "hơn"
            assert expected_deg in single["meaning_vi"]

    def test_ves_rule_always_includes_drop_s_candidate(self):
        """-ves words like moves/curves/solves must generate c[:-1] (move/curve/solve)."""
        for inflected, lemma in (("moves", "move"), ("curves", "curve"), ("solves", "solve")):
            cands = offline_dict.generate_lemmatized_candidates(inflected)
            assert lemma in cands, f"Expected {lemma!r} in candidates for {inflected!r}: {cands}"

            offline_dict._cached_lookup.cache_clear()
            res = offline_dict.lookup_full_dict(inflected)
            assert res is not None
            assert offline_dict.VN_CHAR_REGEX.search(res["meaning_vi"]), (
                f"Expected Vietnamese meaning for {inflected!r}, got {res['meaning_vi']!r}"
            )
            assert res.get("matched_candidate") == lemma

    def test_ying_to_ie_evaluated_before_ing_to_e(self):
        """-ying -> -ie must appear BEFORE -ing -> -e so lying/dying/tying resolve to lie/die/tie."""
        for inflected, expected_ie, wrong_ye in (
            ("lying", "lie", "lye"),
            ("dying", "die", "dye"),
            ("tying", "tie", "tye"),
        ):
            cands = offline_dict.generate_lemmatized_candidates(inflected)
            assert expected_ie in cands
            assert wrong_ye in cands
            assert cands.index(expected_ie) < cands.index(wrong_ye), (
                f"Expected {expected_ie!r} before {wrong_ye!r} in {cands}"
            )

    def test_hyphenated_word_does_not_split_into_individual_components(self):
        """Hyphenated words must NOT fall back to looking up individual split components."""
        cands = offline_dict.generate_lemmatized_candidates("anti-foobar")
        assert "anti-foobar" in cands
        assert "anti foobar" in cands
        assert "antifoobar" in cands
        assert "anti" not in cands
        assert "foobar" not in cands

        offline_dict._cached_lookup.cache_clear()
        assert offline_dict.lookup_full_dict("anti-zzzznotaword") is None

    def test_clean_definition_stops_redirect_cycles_and_depth_limit(self, monkeypatch):
        """_clean_definition must break A->B->A redirect cycles and cap recursion depth at 2."""
        conn = _make_memory_av_db(
            [
                ("alpha", "<h1>alpha</h1>", "xem beta", ""),
                ("beta", "<h1>beta</h1>", "xem alpha", ""),
                ("chain0", "<h1>chain0</h1>", "xem chain1", ""),
                ("chain1", "<h1>chain1</h1>", "xem chain2", ""),
                ("chain2", "<h1>chain2</h1>", "xem chain3", ""),
                ("chain3", "<h1>chain3</h1>", "danh từ: đích cuối cùng", ""),
            ]
        )
        monkeypatch.setattr(offline_dict, "get_db_connection", lambda: conn)
        try:
            # Cycle A -> B -> A must terminate cleanly without RecursionError
            pos_c, meaning_c = offline_dict._clean_definition("xem beta", "<h1>alpha</h1>", "alpha", "alpha")
            assert isinstance(pos_c, str) and isinstance(meaning_c, str)

            # Chain of length 3 (chain0 -> chain1 -> chain2 -> chain3): max depth 2 stops before chain3
            _, meaning_chain = offline_dict._clean_definition("xem chain1", "<h1>chain0</h1>", "chain0", "chain0")
            assert "đích cuối cùng" not in meaning_chain
        finally:
            conn.close()

    def test_bom_stripped_from_row_word_in_single_and_bulk_lookup(self, monkeypatch):
        """Leading \\ufeff BOM in av.word must be stripped in both single and bulk lookups."""

        class _BomCursor:
            def __init__(self, rows):
                self._rows = rows

            def execute(self, sql, params=()):
                self._last_sql = sql
                self._last_params = params
                return self

            def fetchall(self):
                return list(self._rows)

            def fetchone(self):
                return self._rows[0] if self._rows else None

        class _BomConn:
            def __init__(self, rows):
                self._rows = rows

            def cursor(self):
                return _BomCursor(self._rows)

        bom_rows = [
            (
                "\ufeffbomtestword",
                "bɒm",
                "danh từ: từ kiểm tra BOM",
                "<h1>bomtestword</h1><h2>danh từ</h2><ul><li>từ kiểm tra BOM</li></ul>",
            )
        ]
        monkeypatch.setattr(offline_dict, "get_db_connection", lambda: _BomConn(bom_rows))
        offline_dict._cached_lookup.cache_clear()
        try:
            single = offline_dict.lookup_full_dict("bomtestword")
            assert single is not None
            assert single["word"] == "bomtestword"
            assert not single["word"].startswith("\ufeff")

            bulk = offline_dict.lookup_full_dict_bulk(["bomtestword"])
            assert "bomtestword" in bulk
            assert bulk["bomtestword"]["word"] == "bomtestword"
            assert not bulk["bomtestword"]["word"].startswith("\ufeff")
        finally:
            offline_dict._cached_lookup.cache_clear()

    def test_cached_lookup_combines_candidates_into_single_in_query(self, monkeypatch):
        """_cached_lookup must execute ONE parameterized WHERE ... IN (...) query for all candidates."""
        executed_queries = []

        class _SpyCursor:
            def __init__(self, real_cur):
                self._cur = real_cur

            def execute(self, sql, params=()):
                executed_queries.append((sql, tuple(params)))
                return self._cur.execute(sql, params)

            def fetchall(self):
                return self._cur.fetchall()

            def fetchone(self):
                return self._cur.fetchone()

        class _SpyConn:
            def __init__(self, real_conn):
                self._conn = real_conn

            def cursor(self):
                return _SpyCursor(self._conn.cursor())

        mem_conn = _make_memory_av_db(
            [
                ("solves", "<h1>solves</h1>", "động từ: third-person singular of solve", ""),
                ("solve", "<h1>solve</h1><h2>động từ</h2><ul><li>giải quyết</li></ul>", "động từ: giải quyết", "sɒlv"),
            ]
        )
        monkeypatch.setattr(offline_dict, "get_db_connection", lambda: _SpyConn(mem_conn))
        offline_dict._cached_lookup.cache_clear()
        try:
            res = offline_dict._cached_lookup("solves")
            assert res is not None
            assert res[0] == "solve"
            assert res[4] == "solve"
            assert len(executed_queries) == 1, f"Expected 1 batched IN query, got {len(executed_queries)}: {executed_queries}"
            assert "IN (" in executed_queries[0][0].upper()
        finally:
            offline_dict._cached_lookup.cache_clear()
            mem_conn.close()

    def test_ensure_fts_index_checks_only_and_logs_warning_without_rebuilding(self, caplog):
        """ensure_fts_index must ONLY check av_fts vs av row counts and warn — never rebuild on startup."""
        conn = _make_memory_av_db(
            [
                ("apple", "<h1>apple</h1>", "danh từ: quả táo", "ˈæp.əl"),
                ("banana", "<h1>banana</h1>", "danh từ: quả chuối", "bəˈnɑː.nə"),
            ]
        )
        try:
            # Case 1: av_fts table completely missing -> warn, return False, do NOT create av_fts
            with caplog.at_level(logging.WARNING, logger="app.offline_full_dict"):
                ok_missing = offline_dict.ensure_fts_index(conn)
            assert ok_missing is False
            assert any("av_fts" in rec.message for rec in caplog.records)
            fts_exists = conn.execute(
                "SELECT 1 FROM sqlite_master WHERE type='table' AND name='av_fts'"
            ).fetchone()
            assert fts_exists is None, "ensure_fts_index must not create/rebuild av_fts at startup"

            # Case 2: av_fts exists but out of sync (0 indexed vs 2 in av) -> warn, return False, do NOT rebuild
            conn.execute(
                "CREATE VIRTUAL TABLE av_fts USING fts5(word, description, content='av', content_rowid='id', tokenize='unicode61')"
            )
            conn.commit()
            caplog.clear()
            with caplog.at_level(logging.WARNING, logger="app.offline_full_dict"):
                ok_stale = offline_dict.ensure_fts_index(conn)
            assert ok_stale is False
            assert any("av_fts" in rec.message for rec in caplog.records)
            assert conn.execute("SELECT COUNT(*) FROM av_fts_docsize").fetchone()[0] == 0

            # Case 3: import_wiktionary_100k.rebuild_fts_index rebuilds FTS -> then ensure_fts_index returns True
            rebuilt_cnt = wiki_importer.rebuild_fts_index(conn)
            assert rebuilt_cnt == 2
            assert offline_dict.ensure_fts_index(conn) is True
        finally:
            conn.close()

    def test_self_confidence_example_contains_headword(self):
        """COMPOUND_WORDS_MAP['self-confidence'] example sentence must contain 'self-confidence'."""
        entry = offline_dict.COMPOUND_WORDS_MAP["self-confidence"]
        assert "self-confidence" in entry["example_sentence"].lower()


# =====================================================================
# 2. app/vocab_engine.py
# =====================================================================


class TestVocabEngineHardening:
    def test_normalize_pos_empty_unknown_and_phrasal_verb(self):
        """normalize_pos returns '' on empty/unrecognized input and 'phrasal verb' for phr.v variants."""
        assert vocab_engine.normalize_pos("") == ""
        assert vocab_engine.normalize_pos("   ") == ""
        assert vocab_engine.normalize_pos("vocabulary") == ""
        assert vocab_engine.normalize_pos("unknown_pos_xyz") == ""
        assert vocab_engine.normalize_pos("???") == ""

        assert vocab_engine.normalize_pos("phr.v") == "phrasal verb"
        assert vocab_engine.normalize_pos("phr v") == "phrasal verb"
        assert vocab_engine.normalize_pos("phrasal verb") == "phrasal verb"

        assert vocab_engine.normalize_pos("n") == "noun"
        assert vocab_engine.normalize_pos("v.") == "verb"
        assert vocab_engine.normalize_pos("adj") == "adjective"
        assert vocab_engine.normalize_pos("adv") == "adverb"
        assert vocab_engine.normalize_pos("prep") == "preposition"
        assert vocab_engine.normalize_pos("conj") == "conjunction"
        assert vocab_engine.normalize_pos("pron") == "pronoun"
        assert vocab_engine.normalize_pos("interj") == "interjection"

    def test_is_pos_compatible_uses_exact_normalized_pos(self):
        """is_pos_compatible must not conflate adverb/verb or preposition/pronoun/conjunction/noun."""
        assert vocab_engine.is_pos_compatible("adverb", ["adv"]) is True
        assert vocab_engine.is_pos_compatible("adverb", ["v"]) is False
        assert vocab_engine.is_pos_compatible("verb", ["adv"]) is False
        # Preposition/conjunction/pronoun/interjection must NOT be treated as noun ('n' substring bug)
        for non_core_pos in ("preposition", "conjunction", "pronoun", "interjection"):
            assert vocab_engine.is_pos_compatible(non_core_pos, ["v"]) is True

    def test_fetch_thesaurus_adverb_never_prepends_to_or_matches_verb(self, monkeypatch):
        """fetch_thesaurus on an adverb must NOT prepend 'to ' or treat verb BUILTIN entry as matching POS."""
        vocab_engine._THESAURUS_CACHE.clear()
        captured_batch = []

        monkeypatch.setitem(vocab_engine.CURATED_SYNONYMS, "zzzzquietly", ["zzzzverbentry"])
        monkeypatch.setitem(
            vocab_engine.BUILTIN_VOCAB_DB,
            "zzzzverbentry",
            {"ipa": "/z/", "pos": "verb", "vi": "nghĩa động từ sai", "level": "B2"},
        )
        monkeypatch.setattr(vocab_engine, "get_http_session", lambda: (_ for _ in ()).throw(ConnectionError("offline")))
        monkeypatch.setattr(offline_dict, "lookup_full_dict", lambda *a, **kw: None)
        monkeypatch.setattr(offline_dict, "lookup_full_dict_bulk", lambda *a, **kw: {})

        def _fake_batch(words):
            captured_batch.extend(words)
            return {w: f"dịch {w}" for w in words}

        monkeypatch.setattr(vocab_engine, "batch_translate_gtx", _fake_batch)
        monkeypatch.setattr(vocab_engine, "translate_single_word_robust", lambda w: f"dịch {w}")

        try:
            res = vocab_engine.fetch_thesaurus("zzzzquietly")
            assert res["pos"] == "adverb"
            assert not any(w.startswith("to ") for w in captured_batch), (
                f"Adverb should never get 'to ' prefix: {captured_batch}"
            )
            assert "zzzzquietly" in captured_batch
            assert "zzzzverbentry" in captured_batch
            syn_map = {s["word"]: s["meaning_vi"] for s in res["synonyms"]}
            assert syn_map.get("zzzzverbentry") != "nghĩa động từ sai"
        finally:
            vocab_engine._THESAURUS_CACHE.clear()

    def test_no_duplicate_keys_in_any_static_dict_in_vocab_engine(self):
        """AST guard: forbid any duplicate constant key in any dict literal in app/vocab_engine.py."""
        src = pathlib.Path(vocab_engine.__file__).read_text(encoding="utf-8")
        tree = ast.parse(src)
        duplicates = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Dict):
                seen = {}
                for k in node.keys:
                    if isinstance(k, ast.Constant):
                        if k.value in seen:
                            duplicates.append((k.value, seen[k.value], k.lineno))
                        else:
                            seen[k.value] = k.lineno
        assert not duplicates, f"Duplicate dict keys found in app/vocab_engine.py: {duplicates}"

    def test_slapdash_typo_and_verb_pos_fixed(self):
        """'slapdash' must say 'ẩu tả' (not 'ẩu đả'); 'verb' POS must be 'noun'."""
        slap = vocab_engine.THESAURUS_CONTEXT_TRANSLATIONS["slapdash"]
        assert "ẩu tả" in slap
        assert "ẩu đả" not in slap

        assert vocab_engine.PRIMARY_POS_LOOKUP["verb"] == "noun"
        assert vocab_engine.BUILTIN_VOCAB_DB["verb"]["pos"] == "noun"
        assert vocab_engine.get_word_primary_pos("verb") == "noun"

    def test_thesaurus_context_translations_not_used_by_global_translators(self, monkeypatch):
        """THESAURUS_CONTEXT_TRANSLATIONS must not hijack translate_single_word_robust or translate_chunk_gtx."""
        sentinel_word = "zzzthesaurusonly"
        sentinel_vi = "nghĩa riêng thesaurus"
        monkeypatch.setitem(vocab_engine.THESAURUS_CONTEXT_TRANSLATIONS, sentinel_word, sentinel_vi)
        monkeypatch.setattr(offline_dict, "lookup_full_dict", lambda *a, **kw: None)
        monkeypatch.setattr(offline_dict, "lookup_full_dict_bulk", lambda *a, **kw: {})
        monkeypatch.setattr(
            vocab_engine,
            "get_http_session",
            lambda: (_ for _ in ()).throw(ConnectionError("offline")),
        )

        assert vocab_engine.translate_single_word_robust(sentinel_word) != sentinel_vi
        chunk_res = vocab_engine.translate_chunk_gtx([sentinel_word])
        assert chunk_res.get(sentinel_word) != sentinel_vi

    def test_get_clean_example_sentence_uses_whole_word_boundary(self):
        """get_clean_example_sentence must NOT substring-match curated keys ('teacher' != 'ache', 'event' != 'prevent')."""
        sent_teacher = vocab_engine.get_clean_example_sentence("teacher", {}, pos="noun")
        assert "dull ache" not in sent_teacher.lower()
        assert "teacher" in sent_teacher.lower()

        sent_event = vocab_engine.get_clean_example_sentence("event", {}, pos="noun")
        assert "prevent" not in sent_event.lower()
        assert "event" in sent_event.lower()

        sent_software = vocab_engine.get_clean_example_sentence("software", {}, pos="noun")
        assert "aware" not in sent_software.lower()
        assert "software" in sent_software.lower()

    def test_indefinite_article_and_synthesize_clean_sentence(self):
        """Indefinite article helper handles vowel/consonant sounds, silent-h, and /ju:/ or /w/ onsets."""
        helper = vocab_engine.indefinite_article
        # Silent-h -> an
        for w in ("hour", "honest", "honor", "heir"):
            assert helper(w) == "an", f"Expected 'an' for {w!r}"
        # /ju:/ or /w/ onset -> a
        for w in ("university", "useful", "user", "unit", "unique", "uniform", "universal", "european", "one", "once"):
            assert helper(w) == "a", f"Expected 'a' for {w!r}"
        # Regular vowel vs consonant
        assert helper("innovative") == "an"
        assert helper("effective") == "an"
        assert helper("unusual") == "an"
        assert helper("happy") == "a"
        assert helper("robust") == "a"

        # synthesize_clean_sentence uses correct a/an on adjective templates L980-981
        for adj, expected_art in (("honest", "an"), ("effective", "an"), ("unique", "a"), ("useful", "a"), ("universal", "a")):
            sent = vocab_engine.synthesize_clean_sentence(adj, pos="adjective")
            assert f" a {adj} " not in sent if expected_art == "an" else f" an {adj} " not in sent, (
                f"Wrong article in synthesized sentence for {adj!r}: {sent!r}"
            )
