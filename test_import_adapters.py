"""Tests for general vocabulary import adapters, labels, schema normalization, and multi-file coexistence."""
import csv
import io
import os

import docx
import pytest

import app.database as db
from app.parsers import extract_text_from_docx, extract_text_from_txt
from app.vocab_import import ImportSource, detect_and_parse
from app.vocab_import.labels import match_label_key, parse_labeled_line
from app.vocab_import.schema import CANONICAL_KEYS, normalize_entry

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "tests", "fixtures")


def _build_source_from_file(filepath: str) -> ImportSource:
    filename = os.path.basename(filepath)
    ext = os.path.splitext(filename)[1].lower()
    with open(filepath, "rb") as f:
        content = f.read()

    lines = []
    tables = []
    csv_rows = None

    if ext == ".docx":
        raw_text = extract_text_from_docx(content)
        lines = [l for l in raw_text.splitlines() if l.strip()]
        doc = docx.Document(io.BytesIO(content))
        for tbl in doc.tables:
            t_rows = []
            for row in tbl.rows:
                t_rows.append([c.text.strip() for c in row.cells])
            if t_rows:
                tables.append(t_rows)
    elif ext == ".csv":
        decoded = extract_text_from_txt(content)
        lines = [l for l in decoded.splitlines() if l.strip()]
        reader = csv.DictReader(io.StringIO(decoded))
        csv_rows = list(reader)
    else:
        decoded = extract_text_from_txt(content)
        lines = [l for l in decoded.splitlines() if l.strip()]

    return ImportSource(filename=filename, ext=ext, lines=lines, tables=tables, csv_rows=csv_rows)


def test_table_adapter_on_sample_table_docx():
    src = _build_source_from_file(os.path.join(FIXTURES_DIR, "sample_table.docx"))
    adapter, entries, report = detect_and_parse(src)
    assert adapter == "table"
    assert len(entries) == 12
    assert len(report["decks"]) == 2
    assert report["trap_ready"] == 11
    assert report["phrase_count"] == 2
    for entry in entries:
        assert set(CANONICAL_KEYS).issubset(entry.keys())


def test_csv_adapter_on_sample_rich_csv():
    src = _build_source_from_file(os.path.join(FIXTURES_DIR, "sample_rich.csv"))
    adapter, entries, report = detect_and_parse(src)
    assert adapter == "csv"
    assert len(entries) == 10
    assert "IELTS-W1" in report["decks"]
    assert report["decks"]["IELTS-W1"] == 10
    sections = {e["exam_refs"][0]["section"] for e in entries}
    assert len(sections) == 2
    for entry in entries:
        assert set(CANONICAL_KEYS).issubset(entry.keys())


def test_inline_adapter_on_sample_inline_txt():
    src = _build_source_from_file(os.path.join(FIXTURES_DIR, "sample_inline.txt"))
    adapter, entries, report = detect_and_parse(src)
    assert adapter == "inline"
    assert len(entries) == 8
    assert "lesson-3" in report["decks"]
    assert report["decks"]["lesson-3"] == 8
    for entry in entries:
        assert set(CANONICAL_KEYS).issubset(entry.keys())


def test_minimal_csv_falls_back_to_legacy_engine():
    src = _build_source_from_file(os.path.join(FIXTURES_DIR, "sample_minimal.csv"))
    adapter, entries, report = detect_and_parse(src)
    assert adapter is None
    assert entries == []


def test_plain_english_article_returns_none():
    lines = [
        "Global markets reacted calmly to the central bank announcement yesterday.",
        "Analysts noted that inflation expectations remained broadly anchored.",
        "Technology shares led afternoon gains across major European exchanges.",
        "Investors now await Friday employment figures for further policy signals.",
        "Consumer confidence surveys also pointed to modest household resilience.",
        "Manufacturing output held steady despite lingering supply bottlenecks.",
    ]
    src = ImportSource(filename="article.txt", ext=".txt", lines=lines, tables=[], csv_rows=None)
    adapter, entries, report = detect_and_parse(src)
    assert adapter is None
    assert entries == []


def test_normalize_entry_dedupes_removes_self_and_overlap():
    entry = normalize_entry({
        "word": "  Streamline ",
        "pos_raw": "phrasal verb",
        "meaning_vi": " tinh giản ",
        "synonyms": ["simplify", "Simplify", "streamline", "ambiguous", "optimise"],
        "antonyms": ["complicate", "Ambiguous", "STREAMLINE", "complicate"],
    })
    assert entry is not None
    assert set(CANONICAL_KEYS).issubset(entry.keys())
    assert entry["word"] == "Streamline"
    assert entry["pos_raw"] == "phr.v"
    assert entry["synonyms"] == ["simplify", "optimise"]
    assert entry["antonyms"] == ["complicate"]
    assert entry["cefr_level"] in {"A1", "A2", "B1", "B2", "C1", "C2"}


def test_labels_aliases_synonyms():
    assert match_label_key("Syn:") == "synonyms"
    assert match_label_key("≈") == "synonyms"
    assert match_label_key("Từ đồng nghĩa:") == "synonyms"
    k1, v1 = parse_labeled_line("Syn: tough, hardy")
    k2, v2 = parse_labeled_line("≈ quick, rapid")
    k3, v3 = parse_labeled_line("Từ đồng nghĩa: bền bỉ, vững chắc")
    assert (k1, v1) == ("synonyms", "tough, hardy")
    assert (k2, v2) == ("synonyms", "quick, rapid")
    assert (k3, v3) == ("synonyms", "bền bỉ, vững chắc")


def test_multi_file_import_coexists_without_overwrite(tmp_path, monkeypatch):
    temp_db = str(tmp_path / "coexist.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()

    src_table = _build_source_from_file(os.path.join(FIXTURES_DIR, "sample_table.docx"))
    adapter1, entries1, _ = detect_and_parse(src_table)
    assert adapter1 == "table"
    doc1 = db.save_document("sample_table.docx", "docx", "t", 12)
    db.save_exam_words(doc1, entries1)

    src_unit5 = _build_source_from_file(os.path.join(FIXTURES_DIR, "unit5_exam.docx"))
    adapter2, entries2, _ = detect_and_parse(src_unit5)
    assert adapter2 == "exam_card"
    doc2 = db.save_document("unit5_exam.docx", "docx", "u5", 223)
    db.save_exam_words(doc2, entries2)

    all_words = db.get_all_words()
    decks_present = {ref["deck"] for w in all_words for ref in w.get("exam_refs", []) if ref.get("deck")}
    assert "unit-6" in decks_present
    assert "unit-7" in decks_present
    assert "501" in decks_present
    assert "502" in decks_present
    assert "503" in decks_present


def test_upload_endpoint_routes_structured_and_minimal_csv(tmp_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app.main import app

    temp_db = str(tmp_path / "upload_route.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()
    client = TestClient(app)

    # 1. Structured DOCX table
    with open(os.path.join(FIXTURES_DIR, "sample_table.docx"), "rb") as f:
        res = client.post("/api/upload", files={"file": ("sample_table.docx", f.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")})
    assert res.status_code == 200
    body = res.json()
    assert body["structured_import"] is True
    assert body["adapter"] == "table"
    assert body["import_report"]["total"] == 12
    assert body["import_report"]["trap_ready"] == 11

    # 2. Structured rich CSV
    with open(os.path.join(FIXTURES_DIR, "sample_rich.csv"), "rb") as f:
        res2 = client.post("/api/upload", files={"file": ("sample_rich.csv", f.read(), "text/csv")})
    assert res2.status_code == 200
    body2 = res2.json()
    assert body2["structured_import"] is True
    assert body2["adapter"] == "csv"
    assert body2["import_report"]["total"] == 10

    # 3. Structured inline TXT
    with open(os.path.join(FIXTURES_DIR, "sample_inline.txt"), "rb") as f:
        res3 = client.post("/api/upload", files={"file": ("sample_inline.txt", f.read(), "text/plain")})
    assert res3.status_code == 200
    body3 = res3.json()
    assert body3["structured_import"] is True
    assert body3["adapter"] == "inline"
    assert body3["import_report"]["total"] == 8

    # 4. Minimal CSV falls back to legacy engine (no structured_import flag)
    with open(os.path.join(FIXTURES_DIR, "sample_minimal.csv"), "rb") as f:
        res4 = client.post("/api/upload", files={"file": ("sample_minimal.csv", f.read(), "text/csv")})
    assert res4.status_code == 200
    body4 = res4.json()
    assert body4.get("structured_import") is not True
    assert "import_report" not in body4

