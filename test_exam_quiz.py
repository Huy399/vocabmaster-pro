"""Tests for Collocation Cloze (Task 2) and Trap Quiz (Task 3)."""
import os
import pytest

from app.exam_quiz import CLOZE_STOP, check_cloze_answer, pick_cloze_token
from app.parsers import extract_text_from_docx
from app.vocab_import.adapter_exam_card import PHRASE_POS, parse_exam_vocab

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "tests", "fixtures")
UNIT5_DOCX = os.path.join(FIXTURES_DIR, "unit5_exam.docx")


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
