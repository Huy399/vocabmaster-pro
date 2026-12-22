import gzip
import html
import io
import json
import os
import re
import sqlite3
import time
import urllib.request

DB_PATH = os.path.join(os.path.dirname(__file__), "app", "dict_av.db")
KAIKKI_URL = "https://kaikki.org/dictionary/English/kaikki.org-dictionary-English.jsonl"
TARGET_INSERT = 100_000
BATCH_SIZE = 5_000

POS_MAP_VI_EN = {
    "noun": ("danh từ", "noun"),
    "name": ("danh từ", "noun"),
    "verb": ("động từ", "verb"),
    "adj": ("tính từ", "adjective"),
    "adv": ("trạng từ", "adverb"),
    "prep": ("giới từ", "preposition"),
    "conj": ("liên từ", "conjunction"),
    "intj": ("thán từ", "interjection"),
    "pron": ("đại từ", "pronoun"),
}

WORD_ALPHA_RE = re.compile(r"[A-Za-z]")


def truncate_text(text: str, limit: int = 220) -> str:
    if len(text) <= limit:
        return text
    cut = text[: limit - 1].rsplit(" ", 1)[0].rstrip(",;:- ")
    return (cut or text[: limit - 1]) + "…"


def open_jsonl_stream(url: str):
    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "VocabMasterPro-Importer/1.0",
            "Accept-Encoding": "gzip",
        },
    )
    resp = urllib.request.urlopen(req, timeout=60)
    raw = resp
    if resp.headers.get("Content-Encoding", "").lower() == "gzip":
        raw = gzip.GzipFile(fileobj=resp)
    return resp, io.TextIOWrapper(raw, encoding="utf-8", errors="replace")


def extract_entry(d: dict):
    glosses = []
    seen_g = set()
    vi_trans = []
    seen_vi = set()
    example_text = ""

    for t in d.get("translations") or ():
        if t.get("lang_code") == "vi" or t.get("code") == "vi":
            w = (t.get("word") or "").strip()
            if w and w.lower() not in seen_vi:
                seen_vi.add(w.lower())
                vi_trans.append(w)
                if len(vi_trans) >= 3:
                    break

    for s in d.get("senses") or ():
        for g in s.get("glosses") or ():
            g_clean = " ".join(str(g).split())
            if g_clean and g_clean not in seen_g:
                seen_g.add(g_clean)
                glosses.append(g_clean)
                if len(glosses) >= 3:
                    break
        if len(vi_trans) < 3:
            for t in s.get("translations") or ():
                if t.get("lang_code") == "vi" or t.get("code") == "vi":
                    w = (t.get("word") or "").strip()
                    if w and w.lower() not in seen_vi:
                        seen_vi.add(w.lower())
                        vi_trans.append(w)
                        if len(vi_trans) >= 3:
                            break
        if not example_text:
            for ex in s.get("examples") or ():
                ex_t = " ".join(str(ex.get("text") or "").split())
                if 5 <= len(ex_t) <= 140:
                    example_text = ex_t
                    break
        if len(glosses) >= 3 and len(vi_trans) >= 3 and example_text:
            break

    if not glosses:
        return None

    ipa = ""
    for snd in d.get("sounds") or ():
        raw_ipa = (snd.get("ipa") or "").strip().strip("/")
        if raw_ipa:
            ipa = raw_ipa
            break

    vn_pos, en_pos = POS_MAP_VI_EN.get((d.get("pos") or "").lower(), ("từ vựng", "vocabulary"))
    if vi_trans:
        primary_meaning = truncate_text(f"{', '.join(vi_trans)} — {glosses[0]}", 220)
    else:
        primary_meaning = truncate_text(glosses[0], 220)

    return vn_pos, en_pos, primary_meaning, glosses, ipa, example_text, bool(vi_trans)


def rebuild_fts_index(conn: sqlite3.Connection) -> int:
    """Create/rebuild external-content FTS5 index `av_fts` and `va` lookup index."""
    conn.execute(
        "CREATE VIRTUAL TABLE IF NOT EXISTS av_fts "
        "USING fts5(word, description, content='av', content_rowid='id', tokenize='unicode61')"
    )
    conn.execute("INSERT INTO av_fts(av_fts) VALUES('rebuild')")
    has_va = conn.execute(
        "SELECT 1 FROM sqlite_master WHERE type='table' AND name='va'"
    ).fetchone()
    if has_va:
        conn.execute("CREATE INDEX IF NOT EXISTS idx_va_word_lower ON va(word COLLATE NOCASE)")
    conn.commit()
    return conn.execute("SELECT COUNT(*) FROM av_fts_docsize").fetchone()[0]


def main():
    t0 = time.time()
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()

    existing_rows = cur.execute("SELECT word FROM av").fetchall()
    seen = {
        w.lstrip("\ufeff").strip().lower()
        for (w,) in existing_rows
        if w and w.lstrip("\ufeff").strip()
    }
    initial_count = len(existing_rows)
    print(f"Loaded {initial_count} existing rows ({len(seen)} unique words).")

    inserted = 0
    with_vi = 0
    batch = []

    resp, stream = open_jsonl_stream(KAIKKI_URL)
    try:
        for line in stream:
            if not line.strip():
                continue
            try:
                d = json.loads(line)
            except json.JSONDecodeError:
                continue

            word = (d.get("word") or "").strip()
            if (
                not word
                or len(word) < 2
                or len(word) > 60
                or not WORD_ALPHA_RE.search(word)
                or any(ord(c) < 32 for c in word)
            ):
                continue

            w_key = word.lower()
            if w_key in seen:
                continue

            parsed = extract_entry(d)
            if not parsed:
                continue

            vn_pos, en_pos, primary_meaning, glosses, ipa, example_text, has_vi = parsed
            seen.add(w_key)

            desc = f"{vn_pos}: {primary_meaning}"
            w_esc = html.escape(word)
            ipa_html = f"<h3><i>/{html.escape(ipa)}/</i></h3>" if ipa else ""
            li_parts = [primary_meaning] + glosses[1:]
            li_items = "".join(f"<li>{html.escape(g)}</li>" for g in li_parts)
            if example_text:
                li_items += f"<li><i>{html.escape(example_text)}</i></li>"
            html_str = f"<h1>{w_esc}</h1>{ipa_html}<h2>{en_pos}</h2><ul>{li_items}</ul>"

            batch.append((word, html_str, desc, ipa))
            inserted += 1
            if has_vi:
                with_vi += 1

            if len(batch) >= BATCH_SIZE:
                cur.executemany(
                    "INSERT INTO av (word, html, description, pronounce) VALUES (?, ?, ?, ?)",
                    batch,
                )
                conn.commit()
                batch.clear()
                print(f"Inserted {inserted}/{TARGET_INSERT} ({time.time() - t0:.1f}s)...", flush=True)

            if inserted >= TARGET_INSERT:
                break
    finally:
        stream.close()
        resp.close()

    if batch:
        cur.executemany(
            "INSERT INTO av (word, html, description, pronounce) VALUES (?, ?, ?, ?)",
            batch,
        )
        conn.commit()
        batch.clear()

    fts_count = rebuild_fts_index(conn)

    journal_mode = cur.execute("PRAGMA journal_mode").fetchone()[0]
    if str(journal_mode).lower() == "wal":
        cur.execute("PRAGMA wal_checkpoint(TRUNCATE)")

    total_count = cur.execute("SELECT COUNT(*) FROM av").fetchone()[0]
    conn.close()

    elapsed = time.time() - t0
    print(
        f"Done in {elapsed:.1f}s | initial={initial_count} | inserted={inserted} "
        f"(with_vi={with_vi}, en_gloss_only={inserted - with_vi}) | total={total_count} | fts={fts_count}"
    )


if __name__ == "__main__":
    main()
