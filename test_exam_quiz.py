"""Tests for Collocation Cloze (Task 2) and Trap Quiz (Task 3)."""
import os
import random
import re
import pytest
from fastapi.testclient import TestClient

import app.database as db
from app.exam_quiz import (
    CLOZE_STOP,
    build_real_exam_questions,
    build_trap_question,
    check_cloze_answer,
    pick_cloze_token,
    select_trap_words,
)
from app.main import app
from app.parsers import extract_text_from_docx
from app.vocab_import import ImportSource, detect_and_parse
from app.vocab_import.adapter_exam_card import PHRASE_POS, parse_exam_vocab

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "tests", "fixtures")
UNIT5_DOCX = os.path.join(FIXTURES_DIR, "unit5_exam.docx")
TABLE_DOCX = os.path.join(FIXTURES_DIR, "sample_table.docx")


def test_pick_cloze_token_specific_examples():
    r1 = pick_cloze_token("interfere with", "phr.v")
    assert r1 == {"index": 1, "answer": "with", "masked": "interfere ____"}

    r2 = pick_cloze_token("go the extra mile", "idiom")
    assert r2 == {"index": 3, "answer": "mile", "masked": "go the extra ____"}

    r3 = pick_cloze_token("learn the ropes", "idiom")
    assert r3 == {"index": 2, "answer": "ropes", "masked": "learn the ____"}

    r4 = pick_cloze_token("cognitive stamina", "n.p")
    assert r4 == {"index": 0, "answer": "cognitive", "masked": "____ stamina"}


def test_pick_cloze_token_keeps_hyphens():
    r = pick_cloze_token("long-term commitment", "n.p")
    assert r["answer"] == "long-term"
    assert r["masked"] == "____ commitment"


def test_pick_cloze_token_all_unit5_phrases():
    with open(UNIT5_DOCX, "rb") as f:
        lines = [l for l in extract_text_from_docx(f.read()).splitlines() if l.strip()]
    entries = parse_exam_vocab(lines)
    phrase_entries = [e for e in entries if e["pos_raw"] in PHRASE_POS]
    assert len(phrase_entries) > 0

    for entry in phrase_entries:
        res = pick_cloze_token(entry["word"], entry["pos_raw"])
        assert "____" in res["masked"], f"Missing blank in {entry['word']}"
        ans_norm = res["answer"].strip(".,!?;:\"'()").lower().replace("\u2019", "'")
        if entry["pos_raw"] != "phr.v":
            assert ans_norm not in CLOZE_STOP, f"Stop token picked for {entry['word']} ({entry['pos_raw']}): {res}"


def test_check_cloze_answer_accepts_uk_us_variants():
    assert check_cloze_answer("optimise", "optimize") is True
    assert check_cloze_answer("analyze", "analyse") is True
    assert check_cloze_answer("labor", "labour") is True
    assert check_cloze_answer("  Cognitive ", "cognitive") is True
    assert check_cloze_answer("wrong", "cognitive") is False


def _load_unit5_pool():
    with open(UNIT5_DOCX, "rb") as f:
        lines = [l for l in extract_text_from_docx(f.read()).splitlines() if l.strip()]
    entries = parse_exam_vocab(lines)
    for idx, e in enumerate(entries, start=1):
        e["id"] = idx
        e["due_date"] = "2026-01-01T00:00:00+00:00"
        e["lapses"] = 0
    return entries


def _load_table_pool():
    import docx as _docx
    with open(TABLE_DOCX, "rb") as f:
        raw = f.read()
    lines = [l for l in extract_text_from_docx(raw).splitlines() if l.strip()]
    d = _docx.Document(TABLE_DOCX)
    tables = [[[c.text.strip() for c in r.cells] for r in tbl.rows] for tbl in d.tables]
    src = ImportSource(filename="sample_table.docx", ext=".docx", lines=lines, tables=tables)
    _, entries, _ = detect_and_parse(src)
    for idx, e in enumerate(entries, start=1):
        e["id"] = idx
        e["due_date"] = "2026-01-01T00:00:00+00:00"
        e["lapses"] = 0
    return entries


FORBIDDEN_META_RE = re.compile(
    r"distractor option|correct synonym option|correct antonym option|đáp án",
    re.IGNORECASE,
)


def test_trap_quiz_property_200_seeds_and_coverage():
    pool = _load_unit5_pool()
    words_with_syns = [w for w in pool if w.get("synonyms")]
    assert len(words_with_syns) > 0

    # Coverage check: at least 90% of words with synonyms produce a closest question
    rng_cov = random.Random(42)
    built_closest = []
    failed_words = []
    for w in words_with_syns:
        q = build_trap_question(w, "closest", pool, rng_cov)
        if q is not None:
            built_closest.append(q)
        else:
            failed_words.append(w["word"])
    coverage = len(built_closest) / len(words_with_syns)
    assert coverage >= 0.90, f"Closest coverage {coverage:.2%} < 90%; failed: {failed_words}"

    # Property test across 200 seeds (sample across full fixture & both modes)
    for seed in range(200):
        rng = random.Random(seed)
        w = pool[seed % len(pool)]
        for mode in ("closest", "opposite"):
            q = build_trap_question(w, mode, pool, rng)
            if q is None:
                continue
            opts = q["options"]
            assert len(opts) == 4
            assert len({o.lower() for o in opts}) == 4
            ans_idx = q["answer_index"]
            trap_idx = q["trap_index"]
            assert 0 <= ans_idx < 4
            assert trap_idx != ans_idx

            syns_low = {s.lower() for s in w.get("synonyms", [])}
            ants_low = {a.lower() for a in w.get("antonyms", [])}
            w_low = w["word"].lower()
            correct_src = syns_low if mode == "closest" else ants_low
            trap_src = ants_low if mode == "closest" else syns_low

            assert opts[ans_idx].lower() in correct_src
            if trap_idx >= 0:
                assert opts[trap_idx].lower() in trap_src
            else:
                assert len(trap_src) == 0 or q["explain"].get("trap_unavailable") is True

            # No regular distractor belongs to target synonyms U antonyms U {word}
            for i, opt in enumerate(opts):
                if i not in (ans_idx, trap_idx):
                    assert opt.lower() not in (syns_low | ants_low | {w_low})
                assert not FORBIDDEN_META_RE.search(opt)

            assert not FORBIDDEN_META_RE.search(q["stem_html"])
            lengths = [len(o) for o in opts]
            assert min(lengths) > 0
            assert max(lengths) / min(lengths) <= 2.5


def test_trap_quiz_small_pool_and_missing_antonyms():
    pool = _load_table_pool()
    words_with_syns = [w for w in pool if w.get("synonyms")]
    rng = random.Random(7)
    built = 0
    catalyst_q = None
    for w in words_with_syns:
        q = build_trap_question(w, "closest", pool, rng)
        if q is not None:
            built += 1
            if w["word"].lower() == "catalyst":
                catalyst_q = q
    assert built / len(words_with_syns) >= 0.80
    assert catalyst_q is not None
    assert catalyst_q["trap_index"] == -1
    assert catalyst_q["explain"].get("trap_unavailable") is True
    assert len(catalyst_q["options"]) == 4


def test_trap_quiz_real_exam_question_with_volatility():
    pool = _load_unit5_pool()
    rng = random.Random(123)
    real_qs = build_real_exam_questions(pool, "mixed", rng)
    vol_qs = [q for q in real_qs if q["is_real_exam"] and q["word"].lower() == "volatility"]
    assert len(vol_qs) >= 1
    q = vol_qs[0]
    assert q["mode"] == "opposite"
    assert "Câu thật" in q["exam_label"]
    assert not FORBIDDEN_META_RE.search(q["stem_html"])
    for opt in q["options"]:
        assert not FORBIDDEN_META_RE.search(opt)


def test_trap_quiz_stem_html_escapes_script_xss():
    pool = _load_table_pool()
    xss_word = dict(pool[0])
    xss_word["word"] = "innovative"
    xss_word["example_sentence"] = "An innovative <script>alert(1)</script> idea."
    q = build_trap_question(xss_word, "closest", pool, random.Random(1))
    assert q is not None
    assert "<script>" not in q["stem_html"]
    assert "&lt;script&gt;" in q["stem_html"]
    assert "<b>innovative</b>" in q["stem_html"]


def test_trap_quiz_api_validation_small_pool_and_reversal_logging(tmp_path, monkeypatch):
    temp_db = str(tmp_path / "trap_api.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()
    client = TestClient(app)

    # Validation 422s
    assert client.get("/api/quiz/trap?count=0").status_code == 422
    assert client.get("/api/quiz/trap?count=41").status_code == 422
    assert client.get("/api/quiz/trap?mode=xyz").status_code == 422
    assert client.get("/api/quiz/trap?deck=../bad").status_code == 422

    # Pool < 4 words -> empty list with reason=not_enough_words, no crash
    res_small = client.get("/api/quiz/trap?mode=closest&count=5")
    assert res_small.status_code == 200
    body_small = res_small.json()
    assert body_small["questions"] == []
    assert body_small["reason"] == "not_enough_words"

    # Upload Unit 5 fixture and request trap quiz
    with open(UNIT5_DOCX, "rb") as f:
        up = client.post(
            "/api/upload",
            files={"file": ("unit5_exam.docx", f.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    assert up.status_code == 200

    res_q = client.get("/api/quiz/trap?mode=mixed&count=15&deck=&section=&group=")
    assert res_q.status_code == 200
    q_data = res_q.json()
    assert q_data["returned"] == len(q_data["questions"])
    assert q_data["returned"] > 0

    # Find a question with a valid trap_index and submit reversal answer
    q_with_trap = next(q for q in q_data["questions"] if q["trap_index"] >= 0)
    ans_res = client.post("/api/quiz/trap/answer", json={
        "word_id": q_with_trap["word_id"],
        "mode": q_with_trap["mode"],
        "chosen_index": q_with_trap["trap_index"],
        "answer_index": q_with_trap["answer_index"],
        "trap_index": q_with_trap["trap_index"],
        "ms": 2500,
    })
    assert ans_res.status_code == 200
    ans_body = ans_res.json()
    assert ans_body["correct"] is False
    assert ans_body["quality"] == 1
    assert ans_body["trap_type"] == "reversal"

    with db.get_db_context(write=False) as conn:
        log = conn.execute(
            "SELECT quality, mode, trap_type FROM review_logs WHERE word_id = ? ORDER BY id DESC LIMIT 1",
            (q_with_trap["word_id"],),
        ).fetchone()
    assert log is not None
    assert log["quality"] == 1
    assert log["trap_type"] == "reversal"
    assert log["mode"] == f"trap_{q_with_trap['mode']}"


def test_performance_parse_and_trap_quiz_40(tmp_path, monkeypatch):
    import time

    with open(UNIT5_DOCX, "rb") as f:
        raw_bytes = f.read()

    t0 = time.perf_counter()
    lines = [l for l in extract_text_from_docx(raw_bytes).splitlines() if l.strip()]
    parsed = parse_exam_vocab(lines)
    parse_elapsed = time.perf_counter() - t0
    assert len(parsed) == 223
    assert parse_elapsed < 1.0, f"Parse took {parse_elapsed:.3f}s (>= 1.0s)"

    temp_db = str(tmp_path / "perf.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()
    doc_id = db.save_document("unit5_exam.docx", "docx", "perf", 223)
    db.save_exam_words(doc_id, parsed)

    client = TestClient(app)
    # Warm up connection/routing once
    client.get("/api/quiz/trap?mode=mixed&count=5")

    t1 = time.perf_counter()
    res = client.get("/api/quiz/trap?mode=mixed&count=40")
    quiz_elapsed_ms = (time.perf_counter() - t1) * 1000.0
    assert res.status_code == 200
    assert res.json()["returned"] == 40
    assert quiz_elapsed_ms < 150.0, f"GET /api/quiz/trap?count=40 took {quiz_elapsed_ms:.1f}ms (>= 150ms)"


