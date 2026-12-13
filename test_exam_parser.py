"""Tests for Unit 5 exam card parser, DB migrations, and save_exam_words (offline)."""
import os
import sqlite3
from collections import Counter

import pytest

import app.database as db
from app.parsers import extract_text_from_docx
from app.vocab_import.adapter_exam_card import looks_like_exam_vocab, parse_exam_vocab

FIXTURE_DOCX = os.path.join(os.path.dirname(__file__), "tests", "fixtures", "unit5_exam.docx")


@pytest.fixture(scope="module")
def unit5_lines():
    with open(FIXTURE_DOCX, "rb") as f:
        raw_text = extract_text_from_docx(f.read())
    return [line for line in raw_text.splitlines() if line.strip()]


@pytest.fixture(scope="module")
def parsed_entries(unit5_lines):
    return parse_exam_vocab(unit5_lines)


def test_parse_exam_vocab_total_count(parsed_entries):
    assert len(parsed_entries) == 223


def test_parse_exam_vocab_section_counts_order(parsed_entries):
    order = []
    counts = Counter()
    for entry in parsed_entries:
        ref = entry["exam_refs"][0]
        key = (ref["deck"], ref["section"])
        if key not in counts:
            order.append(key)
        counts[key] += 1
    assert [counts[k] for k in order] == [28, 24, 27, 27, 24, 27, 21, 23, 22]


def test_parse_exam_vocab_pos_raw_distribution(parsed_entries):
    expected = {
        "adj": 75,
        "n": 56,
        "n.p": 41,
        "v": 36,
        "idiom": 6,
        "phr.v": 4,
        "adv": 3,
        "adj.p": 1,
        "v.p": 1,
    }
    assert dict(Counter(e["pos_raw"] for e in parsed_entries)) == expected


def test_parse_exam_vocab_streamline_details(parsed_entries):
    streamline = next((e for e in parsed_entries if e["word"].lower() == "streamline"), None)
    assert streamline is not None
    assert streamline["synonyms"] == ["simplify", "optimise", "rationalise", "modernise", "expedite"]
    assert len(streamline["antonyms"]) == 4
    ref = streamline["exam_refs"][0]
    assert ref["deck"] == "501"
    assert "Q15" in ref["questions"]
    assert "503" in ref["also_in"]


def test_parse_exam_vocab_meta_entries(parsed_entries):
    meta_entries = [e for e in parsed_entries if e["example_sentence"] == "" and e["exam_note"] != ""]
    assert len(meta_entries) == 11


def test_parse_exam_vocab_volatility_anchor(parsed_entries):
    matches = [
        e for e in parsed_entries
        if e["exam_role"] == "answer_ant" and e["exam_anchor"] == "volatility"
    ]
    assert len(matches) >= 1


def test_looks_like_exam_vocab_false_on_regular_prose():
    prose_lines = [
        "Artificial intelligence is transforming modern workplaces around the world.",
        "Organizations must invest in continuous training to remain competitive.",
        "Employees benefit from flexible schedules and clear communication channels.",
        "Long-term resilience depends on both technical fluency and human empathy.",
    ]
    assert looks_like_exam_vocab(prose_lines) is False


def test_save_exam_words_idempotent_and_preserves_srs(tmp_path, monkeypatch, parsed_entries):
    temp_db = str(tmp_path / "exam_idempotent.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()

    doc1 = db.save_document("unit5_exam.docx", "docx", "sample", 100)
    saved1 = db.save_exam_words(doc1, parsed_entries)
    unique_words = {e["word"].strip().lower() for e in parsed_entries}
    assert len(saved1) == len(unique_words)

    all_after_1 = db.get_all_words()
    assert len(all_after_1) == len(unique_words)

    # Modify SRS on one word
    target = next(w for w in all_after_1 if w["word"] == "streamline")
    with db.get_db_context(write=True) as conn:
        conn.execute(
            "UPDATE words SET status = 'learning', repetitions = 3, interval = 6, lapses = 2 WHERE id = ?",
            (target["id"],),
        )

    # Re-import exact same entries
    doc2 = db.save_document("unit5_exam_again.docx", "docx", "sample", 100)
    db.save_exam_words(doc2, parsed_entries)

    all_after_2 = db.get_all_words()
    assert len(all_after_2) == len(unique_words)

    target_after = next(w for w in all_after_2 if w["word"] == "streamline")
    # SRS preserved
    assert target_after["status"] == "learning"
    assert target_after["repetitions"] == 3
    assert target_after["interval"] == 6
    assert target_after["lapses"] == 2

    # exam_refs not duplicated by (deck, section)
    ref_keys = [(r.get("deck"), r.get("section")) for r in target_after["exam_refs"]]
    assert len(ref_keys) == len(set(ref_keys))
    assert target_after["cross_exam_count"] == 2


def test_init_db_migrates_legacy_schema_without_losing_data(tmp_path, monkeypatch):
    legacy_db = str(tmp_path / "legacy.db")
    conn = sqlite3.connect(legacy_db)
    conn.execute("""
        CREATE TABLE documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            text_content TEXT,
            word_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
    """)
    conn.execute("""
        CREATE TABLE words (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            document_id INTEGER,
            word TEXT NOT NULL,
            ipa TEXT DEFAULT '',
            pos TEXT DEFAULT '',
            meaning_vi TEXT NOT NULL,
            example_sentence TEXT DEFAULT '',
            example_vi TEXT DEFAULT '',
            distractors TEXT DEFAULT '[]',
            cefr_level TEXT DEFAULT 'B1',
            interval INTEGER DEFAULT 1,
            repetitions INTEGER DEFAULT 0,
            ease_factor REAL DEFAULT 2.5,
            due_date TEXT NOT NULL,
            status TEXT DEFAULT 'new',
            created_at TEXT NOT NULL,
            UNIQUE(word)
        )
    """)
    conn.execute("""
        CREATE TABLE review_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            quality INTEGER NOT NULL,
            mode TEXT NOT NULL,
            reviewed_at TEXT NOT NULL
        )
    """)
    conn.execute(
        "INSERT INTO words (word, meaning_vi, due_date, created_at) VALUES (?, ?, ?, ?)",
        ("resilient", "kiên cường", "2026-01-01T00:00:00+00:00", "2026-01-01T00:00:00+00:00"),
    )
    conn.commit()
    conn.close()

    monkeypatch.setattr(db, "DB_PATH", legacy_db)
    db.init_db()

    with db.get_db_context(write=False) as c:
        word_cols = {r["name"] for r in c.execute("PRAGMA table_info(words)").fetchall()}
        log_cols = {r["name"] for r in c.execute("PRAGMA table_info(review_logs)").fetchall()}
        idx_names = {r["name"] for r in c.execute("PRAGMA index_list(words)").fetchall()}

    for col in ("synonyms", "antonyms", "exam_refs", "exam_note", "exam_role", "exam_anchor", "pos_raw", "cross_exam_count"):
        assert col in word_cols
    assert "trap_type" in log_cols
    assert "idx_words_pos_raw" in idx_names

    rows = db.get_all_words()
    assert len(rows) == 1
    assert rows[0]["word"] == "resilient"
    assert rows[0]["synonyms"] == []
    assert rows[0]["antonyms"] == []
    assert rows[0]["exam_refs"] == []
