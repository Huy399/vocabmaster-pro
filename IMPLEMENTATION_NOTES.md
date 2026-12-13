# Implementation Notes — Vocab Import, Smart Deck, Cloze & Trap Quiz

## Task 0 — Baseline & Initial State

- **Branch:** `feat/exam-deck-trap-quiz` (cut from `main` at `276046e`).
- **Working tree before implementation:** Contained untracked `tests/fixtures/unit5_exam.docx` (verified identical byte-for-byte with the uploaded sample fixture) and `vocab.db.bak_before_exam` (backup of `vocab.db`). Neither was stashed or reset.
- **Baseline pytest run:** `354 passed, 2 warnings in 119.64s` (0 failures). Saved tail to `/tmp/exam_baseline.txt`.
- **Fixture sanity check:** `tests/fixtures/unit5_exam.docx` has `1133` non-empty paragraphs, `0` tables, `223` entries matching `HEAD_RE`, `223` unique lowercase headwords.

## Task 1 — Data Layer & General Import Adapters

1. **Task 1.3 (`app/parsers.py` untouched):** Running `extract_text_from_docx` on `tests/fixtures/unit5_exam.docx` produced all `223/223` lines matching `HEAD_RE`. Therefore `app/parsers.py` was **not** modified. In `app/main.py::upload_document`, `ImportSource.lines` is built from `raw_text.splitlines()` *before* `clean_text()` (which collapses multiple spaces into one).
2. **`also_in` slug normalization (`streamline` & cross-exam refs):** Spec 1.1 (L143, L148), 1.2 (L156), and 1.4 (L247) specify that `also_in` stores mapped deck slugs (`Đề 03` → `"503"` when all file decks follow the `50x` pattern) so `cross_exam_count` unions `{ref.deck}` with `ref.also_in`. Spec 1.6 (L277) informally mentioned `also_in chứa Đề 03`. We followed the canonical schema (mapping `Đề 03` → `"503"` in `also_in`), ensuring `cross_exam_count` deduplicates accurately.
3. **Offline-first `example_vi`:** Per Rule 7 (offline tests, best-effort translation) and Task 4.3 performance targets, structured upload does not perform blocking network calls to Google Translate by default; it preserves any `example_vi` supplied by the source file.
4. **Deck slug preservation:** Clean compact ASCII slugs without spaces (e.g., `IELTS-W1`, `501`) keep their original casing; titles with spaces or diacritics (e.g., `Lesson 3`, `Unit 6`) are slugified to lowercase hyphenated slugs (`lesson-3`, `unit-6`) matching `^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,29}$`.

## Task 2 — Smart Deck & Collocation Cloze

1. **SQLite `json_each` filtering:** Combined `deck` + `section` filters evaluate both `json_extract(j.value, '$.deck') = ?` and `json_extract(j.value, '$.section') = ?` on the **same** `json_each` row `j`. All queries are 100% parameterized and pass `test_security_redteam.py::test_ast_audit_parameterization_compliance`.
2. **Empty query params:** Empty string values for optional query params (`deck=&section=&group=`) are treated as omitted (required by Task 3.2 URL format), while non-empty invalid strings strictly return HTTP `422`.
3. **Collocation Cloze (`phr.v` vs `STOP`):** For `phr.v` entries (such as `culminate in` and `interfere with`), the last token is intentionally blanked to test the phrasal-verb particle per Spec 2.3 (L352), even when the particle (`in`) is in `CLOZE_STOP`. All `n.p`, `adj.p`, `v.p`, and `idiom` entries exclude `CLOZE_STOP`.
4. **Live server smoke check:** Verified on `uvicorn` port `8765` with isolated `VOCAB_DATA_DIR`: uploading `tests/fixtures/unit5_exam.docx` imported 223 words via `exam_card` adapter, and `GET /api/decks/tree` returned 3 decks and 9 sections whose `total` sum equals `223`.

## Task 3 — Trap Quiz (`CLOSEST / OPPOSITE`)

1. **Backward-compatible `update_srs_review`:** Added an optional `trap_type: str = ""` parameter to `update_srs_review` (default `""`) rather than issuing a second `UPDATE` query, keeping the review + log write atomic in one SQLite transaction and preserving all existing call signatures.
2. **Pre-indexed distractor lookup:** `generate_trap_quiz_batch` pre-indexes pool synonyms/antonyms by `(deck, section, pos_raw)`, `(deck, section)`, `(deck, pos_raw)`, `(deck)`, `(pos_raw)`, and global pool so 40 questions build well under the 150 ms budget while keeping `build_trap_question` clean for standalone unit testing.
3. **Real exam questions:** Built via `build_real_exam_questions` for `exam_role in {'answer_syn', 'answer_ant'}` entries whose `exam_anchor` exists in the pool, prioritizing same-deck same-question `distractor` entries as distractors and never exposing `exam_note` text in `stem_html` or `options`.

## Task 4 — Stats, Anki Export, Optional Enrich & Performance

1. **Anki CSV `Exam` tag format:** Appended `Synonyms`, `Antonyms`, `Exam` columns at the end of `exportWordsToCSV()`. To obey Rule 10 (no hardcoded `Unit5`/`501`/`reading1` in `app/`), tags are generated dynamically from `exam_refs` as `Exam::<deck>::<section>` (or `Exam::<deck>` if no section).
2. **Optional thesaurus enrichment:** `POST /api/words/enrich-thesaurus` is strictly opt-in (off by default; button shown in the import report modal only when `trap_ready < total`), validates `deck` and `1 <= limit <= 50`, only populates empty `synonyms`/`antonyms`, and marks `"enriched": "thesaurus"` on the matching `exam_refs` entry.
3. **Performance verified:** Parsing `tests/fixtures/unit5_exam.docx` runs well under `1.0 s`, and `GET /api/quiz/trap?mode=mixed&count=40` runs well under `150 ms` (verified in `test_exam_quiz.py::test_performance_parse_and_trap_quiz_40`).

## Rollback Instructions

- **Code rollback:** `git checkout main` (branch `feat/exam-deck-trap-quiz` has isolated per-task commits and is not pushed).
- **Database rollback:** `cp vocab.db.bak_before_exam vocab.db`.
- **Schema compatibility:** All DB migrations use only `ALTER TABLE ... ADD COLUMN` with safe defaults (`'[]'`, `''`, `1`). Older application versions ignore the extra columns safely.
