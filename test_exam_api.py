"""API tests for Smart Deck filtering (/api/words, /api/words/due, /api/decks/tree)."""
import os
import pytest
from fastapi.testclient import TestClient

import app.database as db
from app.main import app
from app.parsers import extract_text_from_docx
from app.vocab_import.adapter_exam_card import PHRASE_POS, parse_exam_vocab

FIXTURES_DIR = os.path.join(os.path.dirname(__file__), "tests", "fixtures")
UNIT5_DOCX = os.path.join(FIXTURES_DIR, "unit5_exam.docx")
TABLE_DOCX = os.path.join(FIXTURES_DIR, "sample_table.docx")


@pytest.fixture()
def api_env(tmp_path, monkeypatch):
    temp_db = str(tmp_path / "exam_api.db")
    monkeypatch.setattr(db, "DB_PATH", temp_db)
    db.init_db()
    client = TestClient(app)
    return client


def _upload_fixture(client: TestClient, filepath: str):
    filename = os.path.basename(filepath)
    with open(filepath, "rb") as f:
        res = client.post(
            "/api/upload",
            files={"file": (filename, f.read(), "application/vnd.openxmlformats-officedocument.wordprocessingml.document")},
        )
    assert res.status_code == 200, res.text
    return res.json()


def test_words_no_params_backward_compatible(api_env):
    client = api_env
    res_add = client.post("/api/words/manual", json={
        "word": "resilience",
        "meaning_vi": "khả năng phục hồi",
        "ipa": "/rɪˈzɪl.jəns/",
        "pos": "noun",
        "example_sentence": "Resilience helps teams recover.",
    })
    assert res_add.status_code == 200

    res = client.get("/api/words")
    assert res.status_code == 200
    body = res.json()
    assert body["count"] == 1
    assert body["total"] == 1
    assert len(body["words"]) == 1
    assert body["words"][0]["word"] == "resilience"


def test_exam_filters_and_decks_tree(api_env):
    client = api_env
    _upload_fixture(client, UNIT5_DOCX)

    with open(UNIT5_DOCX, "rb") as f:
        lines = [l for l in extract_text_from_docx(f.read()).splitlines() if l.strip()]
    parsed = parse_exam_vocab(lines)
    expected_501 = len({e["word"].lower() for e in parsed if any(r["deck"] == "501" for r in e["exam_refs"])})
    expected_phrase9 = len({e["word"].lower() for e in parsed if e["pos_raw"] in PHRASE_POS})

    # deck=501
    res_501 = client.get("/api/words?deck=501")
    assert res_501.status_code == 200
    assert res_501.json()["count"] == expected_501

    # deck=503&section=reading1
    res_503_r1 = client.get("/api/words?deck=503&section=reading1")
    assert res_503_r1.status_code == 200
    assert res_503_r1.json()["count"] == 23

    # group=phrase9
    res_p9 = client.get("/api/words?group=phrase9")
    assert res_p9.status_code == 200
    assert res_p9.json()["count"] == expected_phrase9

    # cross_only=true
    res_cross = client.get("/api/words?cross_only=true")
    assert res_cross.status_code == 200
    assert res_cross.json()["count"] == 14
    assert all(w["cross_exam_count"] > 1 for w in res_cross.json()["words"])

    # /api/words/due respects filters
    res_due = client.get("/api/words/due?deck=503&section=reading1&limit=100")
    assert res_due.status_code == 200
    assert res_due.json()["count"] == 23

    # /api/decks/tree sums 9 sections to 223
    tree_res = client.get("/api/decks/tree")
    assert tree_res.status_code == 200
    tree = tree_res.json()
    assert len(tree["decks"]) == 3
    section_sum = sum(s["total"] for d in tree["decks"] for s in d["sections"])
    assert section_sum == 223
    assert tree["phrase9"]["total"] == expected_phrase9
    assert tree["cross_exam"]["total"] == 14


def test_decks_tree_combines_multiple_files(api_env):
    client = api_env
    _upload_fixture(client, UNIT5_DOCX)
    _upload_fixture(client, TABLE_DOCX)

    tree_res = client.get("/api/decks/tree")
    assert tree_res.status_code == 200
    tree = tree_res.json()
    deck_slugs = [d["deck"] for d in tree["decks"]]
    assert "unit-6" in deck_slugs
    assert "unit-7" in deck_slugs
    assert "501" in deck_slugs

    res_u6 = client.get("/api/words?deck=unit-6")
    assert res_u6.status_code == 200
    assert res_u6.json()["count"] == 6


def test_invalid_filter_params_return_422_and_unknown_deck_200(api_env):
    client = api_env
    assert client.get("/api/words?deck=../x").status_code == 422
    assert client.get(f"/api/words?deck={'a' * 31}").status_code == 422
    assert client.get("/api/words?section=Foo!").status_code == 422
    assert client.get("/api/words?group=bar").status_code == 422

    assert client.get("/api/words/due?deck=../x").status_code == 422
    assert client.get("/api/words/due?section=Foo!").status_code == 422
    assert client.get("/api/words/due?group=bar").status_code == 422

    res_empty = client.get("/api/words?deck=999")
    assert res_empty.status_code == 200
    assert res_empty.json()["words"] == []
    assert res_empty.json()["count"] == 0


def test_stats_includes_trap_reversal_rate_and_exam_progress(api_env):
    client = api_env
    # Before any trap reviews: trap_reversal_rate == 0
    s0 = client.get("/api/stats").json()
    assert s0["trap_reversal_rate"] == 0
    assert "exam_progress" in s0
    assert "total_words" in s0  # existing keys preserved

    _upload_fixture(client, UNIT5_DOCX)
    s1 = client.get("/api/stats").json()
    assert len(s1["exam_progress"]["decks"]) == 3

    # Run 2 trap answers: 1 reversal, 1 correct -> rate = 0.5
    q_data = client.get("/api/quiz/trap?mode=closest&count=5").json()
    q = next(item for item in q_data["questions"] if item["trap_index"] >= 0)
    r1 = client.post("/api/quiz/trap/answer", json={
        "word_id": q["word_id"],
        "mode": q["mode"],
        "chosen_index": q["trap_index"],
        "answer_index": q["answer_index"],
        "trap_index": q["trap_index"],
        "ms": 2000,
    })
    assert r1.status_code == 200
    r2 = client.post("/api/quiz/trap/answer", json={
        "word_id": q["word_id"],
        "mode": q["mode"],
        "chosen_index": q["answer_index"],
        "answer_index": q["answer_index"],
        "trap_index": q["trap_index"],
        "ms": 2000,
    })
    assert r2.status_code == 200

    s2 = client.get("/api/stats").json()
    assert s2["trap_reversal_rate"] == pytest.approx(0.5, abs=1e-4)


def test_enrich_thesaurus_offline_monkeypatch(api_env, monkeypatch):
    import app.main as main_mod

    client = api_env
    _upload_fixture(client, TABLE_DOCX)

    # Validate bad deck / limit > 50 -> 422
    assert client.post("/api/words/enrich-thesaurus", json={"deck": "../bad", "limit": 10}).status_code == 422
    assert client.post("/api/words/enrich-thesaurus", json={"deck": "unit-7", "limit": 51}).status_code == 422

    # In sample_table.docx, 'catalyst' in unit-7 has synonyms=['trigger','stimulus','spark'] and antonyms=[]
    def fake_fetch_thesaurus(word, **kwargs):
        return {
            "word": word,
            "synonyms": [{"word": "should_not_overwrite"}],
            "antonyms": [{"word": "inhibitor"}, {"word": "deterrent"}],
        }

    monkeypatch.setattr(main_mod, "fetch_thesaurus", fake_fetch_thesaurus)

    res = client.post("/api/words/enrich-thesaurus", json={"deck": "unit-7", "limit": 10})
    assert res.status_code == 200
    body = res.json()
    assert body["enriched_count"] == 1

    words = client.get("/api/words?deck=unit-7").json()["words"]
    cat = next(w for w in words if w["word"] == "catalyst")
    # Existing synonyms preserved, empty antonyms populated
    assert cat["synonyms"] == ["trigger", "stimulus", "spark"]
    assert cat["antonyms"] == ["inhibitor", "deterrent"]
    ref = next(r for r in cat["exam_refs"] if r["deck"] == "unit-7")
    assert ref.get("enriched") == "thesaurus"

