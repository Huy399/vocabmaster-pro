# Implementation Notes — Vocab Import, Smart Deck, Cloze & Trap Quiz

## Task 0 — Baseline & Initial State

- **Branch:** `feat/exam-deck-trap-quiz` (cut from `main` at `276046e`).
- **Working tree before implementation:** Contained untracked `tests/fixtures/unit5_exam.docx` (verified identical byte-for-byte with the uploaded sample fixture) and `vocab.db.bak_before_exam` (backup of `vocab.db`). Neither was stashed or reset.
- **Baseline pytest run:** `354 passed, 2 warnings in 119.64s` (0 failures). Saved tail to `/tmp/exam_baseline.txt`.
- **Fixture sanity check:** `tests/fixtures/unit5_exam.docx` has `1133` non-empty paragraphs, `0` tables, `223` entries matching `HEAD_RE`, `223` unique lowercase headwords.

## Task 1 — Decisions & Spec Clarifications

1. **Task 1.3 (`app/parsers.py` check):** Running `extract_text_from_docx` on `tests/fixtures/unit5_exam.docx` produced all `223/223` lines matching `HEAD_RE`. Therefore `app/parsers.py` was **not** modified. In `app/main.py::upload_document`, `ImportSource.lines` is built from `raw_text.splitlines()` *before* `clean_text()` (which collapses multiple spaces into one).
2. **`also_in` slug normalization (`streamline` & cross-exam refs):** Spec 1.1 (L143, L148), 1.2 (L156), and 1.4 (L247) specify that `also_in` stores mapped deck slugs (`Đề 03` → `"503"` when all file decks follow the `50x` pattern) so `cross_exam_count` unions `{ref.deck}` with `ref.also_in`. Spec 1.6 (L277) informally mentioned `also_in chứa Đề 03`. We followed the canonical schema (mapping `Đề 03` → `"503"` in `also_in`), ensuring `cross_exam_count` deduplicates accurately.
3. **Offline-first `example_vi`:** Per Rule 7 (offline tests, best-effort translation) and Task 4.3 performance target, structured upload does not perform blocking network calls to Google Translate by default; it preserves any `example_vi` supplied by the source file.
4. **Deck slug preservation:** Clean alphanumeric/hyphen/underscore slugs without spaces (e.g., `IELTS-W1`, `501`) keep their original casing; titles with spaces or diacritics (e.g., `Lesson 3`, `Unit 6`) are slugified to lowercase hyphenated slugs (`lesson-3`, `unit-6`) matching `^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,29}$`.

## Rollback Instructions

- Code rollback: `git checkout main` (or revert commits on `feat/exam-deck-trap-quiz`).
- Database rollback: `cp vocab.db.bak_before_exam vocab.db`.
- Forward/backward DB safety: All migrations only use `ALTER TABLE ... ADD COLUMN` with safe defaults; old application code ignores the added columns safely.
