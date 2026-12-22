"""Phase 2 hardening TDD tests for exam_quiz, vocab_import, parsers, and DOCX single-parse upload."""
import io
import json
import os
import random
import struct
import subprocess
import time
import zipfile

import docx
import pymupdf
import pytest
from fastapi.testclient import TestClient

import app.database as db
import app.parsers as parsers
import app.vocab_import as vocab_import
import app.vocab_import.schema as vi_schema
from app.exam_quiz import (
    _build_distractor_index,
    build_real_exam_questions,
    build_trap_question,
    generate_trap_quiz_batch,
    pick_cloze_token,
)
from app.main import app
from app.parsers import (
    extract_text_from_csv,
    extract_text_from_docx,
    extract_text_from_pdf,
    split_into_sentences,
)
from app.vocab_import import ImportSource, detect_and_parse
from app.vocab_import.adapter_exam_card import parse_exam_vocab
from app.vocab_import.adapter_inline import InlineAdapter
from app.vocab_import.adapter_table import TableAdapter
from app.vocab_import.labels import match_label_key
from app.vocab_import.schema import is_valid_import_word, normalize_entry

REPO_ROOT = os.path.dirname(__file__)
FIXTURES_DIR = os.path.join(REPO_ROOT, "tests", "fixtures")
APP_JS_PATH = os.path.join(REPO_ROOT, "app", "static", "app.js")


# ---------------------------------------------------------------------------
# 1. app/exam_quiz.py
# ---------------------------------------------------------------------------

def test_pick_cloze_token_phrv_object_placeholders():
    assert pick_cloze_token("put up with sth", "phr.v") == {
        "index": 2,
        "answer": "with",
        "masked": "put up ____ sth",
    }
    assert pick_cloze_token("rely on someone", "phr.v") == {
        "index": 1,
        "answer": "on",
        "masked": "rely ____ someone",
    }
    assert pick_cloze_token("let sb down", "phr.v") == {
        "index": 2,
        "answer": "down",
        "masked": "let sb ____",
    }
    assert pick_cloze_token("culminate in", "phr.v") == {
        "index": 1,
        "answer": "in",
        "masked": "culminate ____",
    }
    assert pick_cloze_token("depend on sb/sth", "phrasal verb") == {
        "index": 1,
        "answer": "on",
        "masked": "depend ____ sb/sth",
    }
    assert pick_cloze_token("fend for oneself", "phr.v") == {
        "index": 1,
        "answer": "for",
        "masked": "fend ____ oneself",
    }
    # All tokens are placeholders -> fallback to last token
    assert pick_cloze_token("sb sth", "phr.v") == {
        "index": 1,
        "answer": "sth",
        "masked": "sb ____",
    }


def test_pick_cloze_token_python_js_parity():
    cases = [
        ("put up with sth", "phr.v"),
        ("rely on someone", "phr.v"),
        ("let sb down", "phr.v"),
        ("culminate in", "phr.v"),
        ("look after somebody", "phrasal verb"),
        ("bring sth/sb up", "phrasal verb"),
        ("take care of oneself", "phr.v"),
        ("sb something", "phr.v"),
        ("go the extra mile", "idiom"),
        ("bite off more than one's", "idiom"),
        ("in the long run", "idiom"),
        ("cognitive stamina", "n.p"),
        ("the rapid expansion", "n.p"),
        ("highly resilient", "adj.p"),
        ("a well-known fact", "n.p"),
        ("to make ends meet", "v.p"),
        ("the of", "n.p"),
        ("", "n.p"),
    ]
    with open(APP_JS_PATH, "r", encoding="utf-8") as f:
        js_src = f.read()

    # Extract CLOZE_STOP_WORDS .. pickClozeToken block from app.js
    start = js_src.index("const CLOZE_STOP_WORDS =")
    end = js_src.index("const UK_TO_US_SPELLING =")
    snippet = js_src[start:end]

    node_script = (
        snippet
        + "\nconst cases = "
        + json.dumps(cases)
        + ";\nconsole.log(JSON.stringify(cases.map(([p, pos]) => pickClozeToken(p, pos))));\n"
    )
    proc = subprocess.run(
        ["node", "-e", node_script],
        capture_output=True,
        text=True,
        check=True,
    )
    js_results = json.loads(proc.stdout)

    for (phrase, pos_raw), js_res in zip(cases, js_results):
        py_res = pick_cloze_token(phrase, pos_raw)
        assert py_res == js_res, f"Parity mismatch for ({phrase!r}, {pos_raw!r}): py={py_res} vs js={js_res}"


def test_generate_trap_quiz_batch_filters_before_real_exam_questions():
    pool = [
        {
            "id": 1,
            "word": "volatility",
            "pos": "noun",
            "pos_raw": "n",
            "synonyms": ["instability"],
            "antonyms": ["stability"],
            "example_sentence": "Market volatility increased sharply.",
            "exam_refs": [{"deck": "501", "section": "part1_4", "questions": ["Q15"]}],
        },
        {
            "id": 2,
            "word": "stability",
            "pos": "noun",
            "pos_raw": "n",
            "synonyms": ["steadiness"],
            "antonyms": ["volatility"],
            "exam_role": "answer_ant",
            "exam_anchor": "volatility",
            "exam_note": "Correct antonym option A for volatility in Q15",
            "exam_refs": [{"deck": "501", "section": "part1_4", "questions": ["Q15"]}],
        },
        {
            "id": 3,
            "word": "resilient",
            "pos": "adjective",
            "pos_raw": "adj",
            "synonyms": ["tough", "hardy"],
            "antonyms": ["fragile", "brittle"],
            "example_sentence": "A resilient team recovers fast.",
            "exam_refs": [{"deck": "502", "section": "reading1", "questions": ["Q20"]}],
        },
        {
            "id": 4,
            "word": "fragile",
            "pos": "adjective",
            "pos_raw": "adj",
            "synonyms": ["delicate", "weak"],
            "antonyms": ["sturdy", "robust"],
            "example_sentence": "The fragile glass broke.",
            "exam_refs": [{"deck": "502", "section": "reading1", "questions": ["Q21"]}],
        },
        {
            "id": 5,
            "word": "abundant",
            "pos": "adjective",
            "pos_raw": "adj",
            "synonyms": ["plentiful", "ample"],
            "antonyms": ["scarce", "sparse"],
            "example_sentence": "Resources were abundant.",
            "exam_refs": [{"deck": "502", "section": "reading1", "questions": ["Q22"]}],
        },
        {
            "id": 6,
            "word": "velocity",
            "pos": "noun",
            "pos_raw": "n",
            "synonyms": ["quickness", "rapidity"],
            "antonyms": ["slowness", "sluggishness"],
            "exam_refs": [{"deck": "502", "section": "reading1", "questions": ["Q23"]}],
        },
    ]
    qs = generate_trap_quiz_batch(
        pool,
        mode="mixed",
        count=5,
        now="2026-06-01T00:00:00+00:00",
        filters={"deck": "502"},
        rng=random.Random(1),
    )
    assert len(qs) > 0
    returned_words = {q["word"].lower() for q in qs}
    assert "volatility" not in returned_words, f"Deck 501 real-exam question leaked into deck 502 filter: {qs}"


def test_build_real_exam_questions_iterates_all_ans_refs():
    pool = [
        {
            "id": 10,
            "word": "streamline",
            "pos": "verb",
            "pos_raw": "v",
            "synonyms": ["simplify"],
            "antonyms": ["complicate"],
            "example_sentence": "We must streamline the workflow.",
            "exam_refs": [{"deck": "502", "section": "part1_4", "questions": ["Q15"]}],
        },
        {
            "id": 11,
            "word": "simplify",
            "pos": "verb",
            "pos_raw": "v",
            "synonyms": [],
            "antonyms": [],
            "exam_role": "answer_syn",
            "exam_anchor": "streamline",
            "exam_note": "Correct synonym option B for streamline in Q15",
            "exam_refs": [
                {"deck": "501", "section": "reading1", "questions": []},
                {"deck": "502", "section": "part1_4", "questions": ["Q15"]},
            ],
        },
        {
            "id": 12,
            "word": "hesitate",
            "pos": "verb",
            "pos_raw": "v",
            "synonyms": [],
            "antonyms": [],
            "exam_role": "distractor",
            "exam_refs": [{"deck": "502", "section": "part1_4", "questions": ["Q15"]}],
        },
        {
            "id": 13,
            "word": "decorate",
            "pos": "verb",
            "pos_raw": "v",
            "synonyms": [],
            "antonyms": [],
            "exam_role": "distractor",
            "exam_refs": [{"deck": "502", "section": "part1_4", "questions": ["Q15"]}],
        },
    ]
    real_qs = build_real_exam_questions(pool, "closest", random.Random(42))
    assert len(real_qs) == 1
    q = real_qs[0]
    assert "Q15" in q["exam_label"]
    assert "502" in q["exam_label"]
    # Neither 'hesitate' nor 'decorate' is in any synonyms/antonyms list, so they can ONLY
    # be selected if build_real_exam_questions read ans_refs[1] -> ("502", "Q15").
    assert "hesitate" in q["options"] and "decorate" in q["options"]


def test_build_trap_question_falls_back_on_trap_length_ratio_mismatch():
    target = {
        "id": 1,
        "word": "huge",
        "pos": "adjective",
        "pos_raw": "adj",
        "synonyms": ["vast"],
        "antonyms": ["extraordinarily minuscule"],  # ratio 25/4 = 6.25 > 2.5
        "example_sentence": "It was a huge success.",
    }
    pool = [
        target,
        {"id": 2, "word": "a", "synonyms": ["calm", "bold"], "antonyms": ["wild"]},
        {"id": 3, "word": "b", "synonyms": ["neat", "pure"], "antonyms": ["dull"]},
        {"id": 4, "word": "c", "synonyms": ["warm", "keen"], "antonyms": ["cold"]},
    ]
    q = build_trap_question(target, "closest", pool, random.Random(7))
    assert q is not None, "Question should fall back to trap_index=-1 instead of returning None"
    assert len(q["options"]) == 4
    assert q["trap_index"] == -1
    assert q["explain"].get("trap_unavailable") is True
    assert q["options"][q["answer_index"]] == "vast"


def test_build_distractor_index_deduplicates_buckets_case_insensitively():
    pool = [
        {
            "id": 1,
            "word": "alpha",
            "pos_raw": "adj",
            "synonyms": ["Quick", "quick", "Rapid"],
            "antonyms": ["Slow"],
            "exam_refs": [{"deck": "501", "section": "part1_4"}],
        },
        {
            "id": 2,
            "word": "beta",
            "pos_raw": "adj",
            "synonyms": ["QUICK", "rapid"],
            "antonyms": ["slow", "Brisk"],
            "exam_refs": [{"deck": "501", "section": "part1_4"}],
        },
    ]
    idx = _build_distractor_index(pool)
    for bucket_name in ("all_terms",):
        vals = idx[bucket_name]
        assert len(vals) == len({v.lower() for v in vals}), f"Duplicates in {bucket_name}: {vals}"
    for mapping_name in ("by_pos", "by_deck", "by_deck_pos", "by_ds", "by_ds_pos"):
        for k, vals in idx[mapping_name].items():
            assert len(vals) == len({v.lower() for v in vals}), f"Duplicates in {mapping_name}[{k}]: {vals}"


def test_generate_trap_quiz_batch_used_word_modes_without_ids():
    # Words have NO 'id' key at all -> must NOT collide under (None, mode)
    pool = [
        {"word": "alpha", "pos_raw": "adj", "synonyms": ["brave"], "antonyms": ["timid"], "example_sentence": "Alpha test."},
        {"word": "gamma", "pos_raw": "adj", "synonyms": ["calm"], "antonyms": ["angry"], "example_sentence": "Gamma test."},
        {"word": "delta", "pos_raw": "adj", "synonyms": ["clean"], "antonyms": ["dirty"], "example_sentence": "Delta test."},
        {"word": "sigma", "pos_raw": "adj", "synonyms": ["eager"], "antonyms": ["weary"], "example_sentence": "Sigma test."},
        {"word": "omega", "pos_raw": "adj", "synonyms": ["loyal"], "antonyms": ["false"], "example_sentence": "Omega test."},
        {"word": "kappa", "pos_raw": "adj", "synonyms": ["sharp"], "antonyms": ["blunt"], "example_sentence": "Kappa test."},
    ]
    qs = generate_trap_quiz_batch(pool, mode="closest", count=5, now="2026-06-01T00:00:00+00:00", rng=random.Random(3))
    assert len(qs) == 5
    assert len({q["word"].lower() for q in qs}) == 5


# ---------------------------------------------------------------------------
# 2. app/vocab_import/
# ---------------------------------------------------------------------------

def test_detect_and_parse_normalizes_each_entry_once(monkeypatch):
    call_count = 0
    orig_normalize = vi_schema.normalize_entry

    def _counting_normalize(*args, **kwargs):
        nonlocal call_count
        call_count += 1
        return orig_normalize(*args, **kwargs)

    # Patch every reference where normalize_entry could be called
    monkeypatch.setattr(vi_schema, "normalize_entry", _counting_normalize)
    monkeypatch.setattr(vocab_import, "normalize_entry", _counting_normalize)
    for mod_name in ("adapter_table", "adapter_csv", "adapter_inline", "adapter_exam_card"):
        mod = getattr(vocab_import, mod_name, None)
        if mod is not None and hasattr(mod, "normalize_entry"):
            monkeypatch.setattr(mod, "normalize_entry", _counting_normalize)

    # 1. TableAdapter
    tbl_src = ImportSource(
        filename="t.docx",
        ext=".docx",
        tables=[[
            ["Word", "Meaning", "Synonyms"],
            ["resilient", "kiên cường", "tough, hardy"],
            ["meticulous", "tỉ mỉ", "careful, thorough"],
        ]],
    )
    call_count = 0
    adapter, entries, _ = detect_and_parse(tbl_src)
    assert adapter == "table" and len(entries) == 2
    assert call_count == 2, f"TableAdapter normalized {call_count} times for 2 entries"

    # 2. CsvAdapter
    csv_src = ImportSource(
        filename="c.csv",
        ext=".csv",
        csv_rows=[
            {"word": "resilient", "meaning": "kiên cường", "synonyms": "tough"},
            {"word": "abundant", "meaning": "dồi dào", "synonyms": "ample"},
        ],
    )
    call_count = 0
    adapter, entries, _ = detect_and_parse(csv_src)
    assert adapter == "csv" and len(entries) == 2
    assert call_count == 2, f"CsvAdapter normalized {call_count} times for 2 entries"

    # 3. InlineAdapter
    inline_lines = [
        "1. resilient (adj): kiên cường",
        "Syn: tough, hardy",
        "2. abundant (adj): dồi dào",
        "3. coherent (adj): mạch lạc",
        "4. diligent (adj): chăm chỉ",
        "5. eloquent (adj): hùng biện",
    ]
    call_count = 0
    adapter, entries, _ = detect_and_parse(ImportSource(filename="i.txt", ext=".txt", lines=inline_lines))
    assert adapter == "inline" and len(entries) == 5
    assert call_count == 5, f"InlineAdapter normalized {call_count} times for 5 entries"

    # 4. ExamCardAdapter
    exam_lines = [
        "MÃ ĐỀ 501",
        "1.1. Part 1–4",
        "1. resilient  /rɪˈzɪl.jənt/  (adj)",
        "Nghĩa tiếng Việt: kiên cường",
        "Đồng nghĩa: tough, hardy",
        "2. abundant  /əˈbʌn.dənt/  (adj)",
        "Nghĩa tiếng Việt: dồi dào",
        "3. coherent  /kəʊˈhɪə.rənt/  (adj)",
        "Nghĩa tiếng Việt: mạch lạc",
        "4. diligent  /ˈdɪl.ɪ.dʒənt/  (adj)",
        "Nghĩa tiếng Việt: chăm chỉ",
        "5. eloquent  /ˈel.ə.kwənt/  (adj)",
        "Nghĩa tiếng Việt: hùng biện",
    ]
    call_count = 0
    adapter, entries, _ = detect_and_parse(ImportSource(filename="e.docx", ext=".docx", lines=exam_lines))
    assert adapter == "exam_card" and len(entries) == 5
    assert call_count == 5, f"ExamCardAdapter normalized {call_count} times for 5 entries"


def test_inline_adapter_pos_or_ipa_takes_priority_over_label(monkeypatch):
    # Even when a headword collides with a label alias (or a label has parens),
    # a line matching INLINE_RE with POS or IPA must be treated as an entry, not a label.
    lines = [
        "example (n) /ɪɡˈzɑːmpl/: ví dụ minh họa",
        "Syn: instance, sample",
        "meaning (n): ý nghĩa",
        "context /ˈkɒn.tekst/: ngữ cảnh",
        "source (n) /sɔːrs/: nguồn gốc",
        "level (n): cấp độ",
    ]
    # Verify specifically that if parse_labeled_line would match a line that ALSO has POS/IPA,
    # InlineAdapter still treats it as an inline entry!
    import app.vocab_import.adapter_inline as mod_inline

    orig_pll = mod_inline.parse_labeled_line

    def _greedy_label(line: str):
        # Simulate a label match on lines starting with 'example' or 'meaning'
        if line.lower().startswith("example (n)"):
            return "example", "fake"
        return orig_pll(line)

    monkeypatch.setattr(mod_inline, "parse_labeled_line", _greedy_label)

    src = ImportSource(filename="labels_collision.txt", ext=".txt", lines=lines)
    adapter_inst = InlineAdapter()
    assert adapter_inst.score(src) >= 0.6
    parsed = adapter_inst.parse(src)
    words = [e["word"].lower() for e in parsed]
    assert words == ["example", "meaning", "context", "source", "level"]
    assert parsed[0]["synonyms"] == ["instance", "sample"]


def test_exam_card_role_regex_multiword_anchors_and_deck_reset_and_50x_also_in():
    lines = [
        "MÃ ĐỀ 501",
        "1.3. Reading 2",
        "1. put up with  /pʊt ʌp wɪð/  (phr.v)",
        "Nghĩa tiếng Việt: chịu đựng",
        "Đồng nghĩa: tolerate, endure",
        "Vị trí: Reading 2 Q18 | Cũng gặp ở: Đề 503 • Ngữ cảnh: \"She had to put up with the noise.\"",
        "2. tolerate  /ˈtɒl.ə.reɪt/  (v)",
        "Nghĩa tiếng Việt: tha thứ, chịu đựng",
        "Đồng nghĩa: accept, bear",
        "Vị trí: Reading 2 Q18 • Ngữ cảnh: Correct synonym option B for put up with in Q18",
        "3. withdraw  /wɪðˈdrɔː/  (v)",
        "Nghĩa tiếng Việt: rút lui",
        "Đồng nghĩa: retreat, pull back",
        "Vị trí: Reading 2 Q19 • Ngữ cảnh: Đáp án trái nghĩa A với take off trong Q19",
        "MÃ ĐỀ 502",
        "4. resilient  /rɪˈzɪl.jənt/  (adj)",
        "Nghĩa tiếng Việt: kiên cường",
        "Đồng nghĩa: tough, hardy",
        "Vị trí: Q05 | Cũng gặp ở: Đề 503 • Ngữ cảnh: \"Resilient teams adapt quickly.\"",
        "5. abundant  /əˈbʌn.dənt/  (adj)",
        "Nghĩa tiếng Việt: dồi dào",
        "Đồng nghĩa: ample, plentiful",
    ]
    entries = parse_exam_vocab(lines)
    by_word = {e["word"].lower(): e for e in entries}

    # Multi-word anchors
    assert by_word["tolerate"]["exam_role"] == "answer_syn"
    assert by_word["tolerate"]["exam_anchor"] == "put up with"
    assert by_word["withdraw"]["exam_role"] == "answer_ant"
    assert by_word["withdraw"]["exam_anchor"] == "take off"

    # DECK_RE resets current_section (resilient in deck 502 must NOT inherit 'reading2' from deck 501)
    res_ref = by_word["resilient"]["exam_refs"][0]
    assert res_ref["deck"] == "502"
    assert res_ref["section"] == ""

    # 3-digit 50x preserved in also_in as "503" (NOT "de-503")
    assert "503" in by_word["put up with"]["exam_refs"][0]["also_in"]
    assert "de-503" not in by_word["put up with"]["exam_refs"][0]["also_in"]
    assert "503" in res_ref["also_in"]


def test_schema_allows_latin_loanwords_blocks_vietnamese():
    for loan in ("café", "naïve", "résumé", "façade", "cliché", "fiancé", "déjà vu", "cafe\u0301"):
        assert is_valid_import_word(loan) is True, f"Valid Latin loanword rejected: {loan!r}"
        norm = normalize_entry({"word": loan, "meaning_vi": "nghĩa"})
        assert norm is not None, f"normalize_entry dropped valid loanword: {loan!r}"

    for vn in (
        "từ vựng",
        "đồng nghĩa",
        "bền bỉ",
        "kiên cường",
        "học tập",
        "ăn uống",
        "cô ấy",
        "mỹ",
        "hỏi",
        "bạn",
        "a\u0302\u0301",
        "o\u031b",
    ):
        assert is_valid_import_word(vn) is False, f"Vietnamese word wrongly accepted: {vn!r}"


def test_table_adapter_finds_header_within_first_3_rows():
    table_with_banner = [
        ["UNIT 9 VOCABULARY LIST", "", ""],
        ["Compiled for IELTS", "", ""],
        ["Word", "Meaning", "Synonyms"],
        ["resilient", "kiên cường", "tough, hardy"],
        ["coherent", "mạch lạc", "logical, clear"],
    ]
    src = ImportSource(filename="unit9.docx", ext=".docx", tables=[table_with_banner])
    adapter = TableAdapter()
    assert adapter.score(src) == 0.9
    name, entries, _ = detect_and_parse(src)
    assert name == "table"
    assert [e["word"] for e in entries] == ["resilient", "coherent"]


def test_match_label_key_strips_bom():
    assert match_label_key("\ufeffWord") == "word"
    assert match_label_key("\ufeffTừ đồng nghĩa:") == "synonyms"
    assert match_label_key(" \ufeffMeaning") == "meaning"


def test_schema_handles_empty_and_phrasal_verb_pos(monkeypatch):
    # Simulate @backend's updated normalize_pos returning "" on unknown and "phrasal verb" on "phr.v"
    def _new_normalize_pos(raw):
        r = (raw or "").strip().lower()
        if r in ("phr.v", "phr v", "phrasal verb"):
            return "phrasal verb"
        if r in ("n", "noun"):
            return "noun"
        return ""

    monkeypatch.setattr(vi_schema, "normalize_pos", _new_normalize_pos)
    e1 = normalize_entry({"word": "give up", "pos_raw": "phr.v", "meaning_vi": "từ bỏ"})
    assert e1["pos"] == "phrasal verb"
    assert e1["pos_raw"] == "phr.v"

    e2 = normalize_entry({"word": "serendipity", "pos": "mystery_tag", "meaning_vi": "tình cờ may mắn"})
    assert e2 is not None
    assert e2["pos"] == ""


# ---------------------------------------------------------------------------
# 3. app/parsers.py & app/main.py::upload_document
# ---------------------------------------------------------------------------

def test_csv_keeps_empty_header_cells_and_exact_token_matching():
    # Case A: leading empty header cell must NOT shift column indices left
    csv_empty_hdr = ",Title,Text\n1,MetaHeaderVal,The resilient engineers improved the system.\n".encode("utf-8")
    out_a = extract_text_from_csv(csv_empty_hdr)
    assert "resilient" in out_a.lower(), f"Column index shifted left: {out_a!r}"
    assert "MetaHeaderVal" not in out_a, f"Metadata column leaked due to index shift: {out_a!r}"

    # Case B: headerless CSV whose first row contains 'rapid' ('id' substring) and 'purpose' ('pos' substring)
    csv_no_hdr = (
        "rapid,The rapid growth transformed urban infrastructure.\n"
        "purpose,A clear purpose guides resilient teams forward.\n"
    ).encode("utf-8")
    out_b = extract_text_from_csv(csv_no_hdr)
    assert "rapid" in out_b.lower(), f"First data row falsely detected as header due to substring 'id': {out_b!r}"
    assert "purpose" in out_b.lower()


def test_pdf_does_not_duplicate_table_text():
    pdf_doc = pymupdf.open()
    page = pdf_doc.new_page(width=595, height=842)
    page.insert_text((50, 60), "OUTSIDEPROSE88 introduces the vocabulary table.", fontsize=12)

    # Draw an explicit 2x2 bordered table so PyMuPDF find_tables() detects it reliably
    x0, y0, x1, y1 = 50, 100, 450, 180
    mid_x, mid_y = 250, 140
    shape = page.new_shape()
    shape.draw_rect(pymupdf.Rect(x0, y0, x1, y1))
    shape.draw_line((mid_x, y0), (mid_x, y1))
    shape.draw_line((x0, mid_y), (x1, mid_y))
    shape.finish(color=(0, 0, 0), width=1)
    shape.commit()

    page.insert_text((60, 125), "Word", fontsize=11)
    page.insert_text((260, 125), "Meaning", fontsize=11)
    page.insert_text((60, 165), "QUASARCELL99", fontsize=11)
    page.insert_text((260, 165), "UniqueTestCell", fontsize=11)
    page.insert_text((50, 230), "AFTERTABLE77 concludes the page.", fontsize=12)

    pdf_bytes = pdf_doc.write()
    extracted = extract_text_from_pdf(pdf_bytes)

    assert "OUTSIDEPROSE88" in extracted
    assert "AFTERTABLE77" in extracted
    assert extracted.count("QUASARCELL99") == 1, f"Table cell duplicated in PDF extraction:\n{extracted}"


def test_split_into_sentences_no_redos_and_preserves_non_ipa_slashes():
    # Adversarial ReDoS input targeting \s*\d+\s+[A-Z\s-]{2,}\s*\([a-z,.\s]+\)
    # Must complete well under 50ms.
    adversarial = "\n" + "1 " + ("A " * 150) + "(\n" + "1 " + ("B" * 200) + (" " * 150) + "(\n"
    t0 = time.perf_counter()
    split_into_sentences(adversarial)
    elapsed_ms = (time.perf_counter() - t0) * 1000.0
    assert elapsed_ms < 50.0, f"Potential ReDoS in split_into_sentences: took {elapsed_ms:.1f}ms"

    # Non-IPA slashes (and/or, input/output/error, dates) must NOT be stripped or produce mangled duplicates;
    # real IPA MUST be stripped.
    sample = (
        "12 BIOME (n)\n"
        "/ˈbaɪ.əʊm/\n"
        "Engineers handle input/output/error streams and/or buffers before 12/05/2025 reliably.\n"
    )
    sents = split_into_sentences(sample)
    assert len(sents) >= 1
    for s in sents:
        assert "ˈbaɪ.əʊm" not in s, f"IPA was not stripped: {sents}"
        assert "input/output/error" in s, f"Plain English slash stripped in sentence: {s!r}"
        assert "and/or" in s, f"'and/or' stripped in sentence: {s!r}"
        assert "12/05/2025" in s, f"Date slash stripped in sentence: {s!r}"


def test_docx_zip_bomb_counts_actual_decompressed_bytes(monkeypatch):
    # Create a real valid DOCX whose decompressed XML is ~12KB (> 2048 limit),
    # and simulate a spoofed ZipInfo.file_size header reporting 1 byte.
    # Without actual chunk-streamed byte counting, extract_text_from_docx would trust
    # the spoofed header and extract the document text instead of rejecting it.
    doc = docx.Document()
    doc.add_paragraph("Resilient engineering " * 500)
    bio = io.BytesIO()
    doc.save(bio)
    valid_bytes = bio.getvalue()

    orig_infolist = zipfile.ZipFile.infolist

    def _spoofed_infolist(self):
        infos = orig_infolist(self)
        for info in infos:
            info.file_size = 1
        return infos

    monkeypatch.setattr(zipfile.ZipFile, "infolist", _spoofed_infolist)
    monkeypatch.setattr(parsers, "MAX_DOCX_UNCOMPRESSED_SIZE", 2048)
    assert extract_text_from_docx(valid_bytes) == ""


def test_upload_document_parses_docx_only_once(tmp_path, monkeypatch):
    temp_db = str(tmp_path / "single_parse.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()

    open_count = 0
    orig_doc = docx.Document

    def _counting_doc(*args, **kwargs):
        nonlocal open_count
        open_count += 1
        return orig_doc(*args, **kwargs)

    monkeypatch.setattr(docx, "Document", _counting_doc)

    client = TestClient(app)
    with open(os.path.join(FIXTURES_DIR, "sample_table.docx"), "rb") as f:
        res = client.post(
            "/api/upload",
            files={
                "file": (
                    "sample_table.docx",
                    f.read(),
                    "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
                )
            },
        )
    assert res.status_code == 200
    body = res.json()
    assert body["structured_import"] is True
    assert body["adapter"] == "table"
    assert body["import_report"]["total"] == 12
    assert open_count == 1, f"docx.Document was called {open_count} times during upload (expected 1)"
