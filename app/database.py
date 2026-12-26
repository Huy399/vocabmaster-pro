"""
Database management with SQLite for Vocabulary Learning Application.
"""
import sqlite3
import json
import math
import os
import re
import logging
import threading
from contextlib import contextmanager
from contextvars import ContextVar, Token
from datetime import datetime, timezone
from typing import List, Dict, Any, Optional
from app.srs import calculate_sm2, FSRSEngine, FSRSRating, CardState, detect_leech

logger = logging.getLogger(__name__)


_data_dir = os.environ.get("VOCAB_DATA_DIR", "").strip()
if _data_dir:
    os.makedirs(_data_dir, exist_ok=True)
    DB_PATH = os.path.join(_data_dir, "vocab.db")
else:
    DB_PATH = os.path.join(os.path.dirname(os.path.dirname(__file__)), "vocab.db")

# Per-user isolation context (None => legacy/default DB_PATH for lifespan & DEV_NO_AUTH tests)
current_user_id: ContextVar[Optional[str]] = ContextVar("current_user_id", default=None)
_SAFE_UID_RE = re.compile(r"^[A-Za-z0-9_-]{1,128}$")
_USER_DB_INIT_LOCK = threading.Lock()
_INITIALIZED_USER_DBS: set[str] = set()


def validate_user_id(uid: str) -> str:
    """Strictly validate user UID against path traversal and unsafe characters."""
    if not isinstance(uid, str) or not _SAFE_UID_RE.fullmatch(uid):
        raise ValueError("Invalid user ID")
    return uid


def set_current_user_id(uid: Optional[str]) -> Token:
    """Bind validated user UID (or None) into the current execution context."""
    safe_uid = validate_user_id(uid) if uid is not None else None
    return current_user_id.set(safe_uid)


def reset_current_user_id(token: Token) -> None:
    """Restore previous user UID context."""
    current_user_id.reset(token)


def get_current_user_id() -> Optional[str]:
    """Return active user UID in the current execution context, or None."""
    return current_user_id.get()


def get_users_base_dir() -> str:
    """Return canonical `<VOCAB_DATA_DIR>/users` directory, creating it if needed."""
    data_dir = (os.environ.get("VOCAB_DATA_DIR") or "").strip()
    if not data_dir:
        data_dir = os.path.dirname(os.path.abspath(DB_PATH))
    users_base = os.path.join(data_dir, "users")
    os.makedirs(users_base, exist_ok=True)
    return os.path.realpath(users_base)


def get_user_data_dir(uid: str) -> str:
    """Return canonical `<VOCAB_DATA_DIR>/users/<uid>` directory with strict path confinement."""
    safe_uid = validate_user_id(uid)
    base_real = get_users_base_dir()
    candidate = os.path.join(base_real, safe_uid)
    if os.path.islink(candidate):
        raise ValueError("Symlink user directory is not allowed")
    target_real = os.path.realpath(candidate)
    try:
        if os.path.commonpath([base_real, target_real]) != base_real or target_real == base_real:
            raise ValueError("User data directory escapes users base directory")
    except ValueError as exc:
        raise ValueError("User data directory escapes users base directory") from exc
    os.makedirs(target_real, exist_ok=True)
    return target_real


def _ensure_user_db_initialized(db_path: str) -> None:
    """Lazily initialize a user's SQLite DB exactly once across threads."""
    with _USER_DB_INIT_LOCK:
        if db_path in _INITIALIZED_USER_DBS and os.path.isfile(db_path):
            return
        parent_dir = os.path.dirname(db_path)
        if parent_dir:
            os.makedirs(parent_dir, exist_ok=True)
        init_db(db_path=db_path)
        _INITIALIZED_USER_DBS.add(db_path)


def get_effective_db_path() -> str:
    """Resolve active SQLite DB path: per-user `<data>/users/<uid>/vocab.db` or default `DB_PATH`."""
    uid = current_user_id.get()
    if uid is None:
        return DB_PATH
    user_dir = get_user_data_dir(uid)
    db_path = os.path.join(user_dir, "vocab.db")
    _ensure_user_db_initialized(db_path)
    return db_path

def safe_json_loads(data: Any) -> list:
    """Giải mã JSON danh sách an toàn, chống crash khi dữ liệu null hoặc malformed."""
    if not data:
        return []
    try:
        res = json.loads(data)
        return res if isinstance(res, list) else []
    except (json.JSONDecodeError, TypeError):
        return []


def _hydrate_word_row(row: sqlite3.Row) -> Dict[str, Any]:
    """Chuyển đổi SQLite row thành dict chuẩn hóa kèm distractors, metadata đề thi và cờ is_leech."""
    d = dict(row)
    d["distractors"] = safe_json_loads(d.get("distractors"))
    d["synonyms"] = safe_json_loads(d.get("synonyms"))
    d["antonyms"] = safe_json_loads(d.get("antonyms"))
    d["exam_refs"] = safe_json_loads(d.get("exam_refs"))
    d["is_leech"] = detect_leech(int(d.get("lapses") or 0))
    return d


def _normalize_quality(quality: Any) -> int:
    """Chuẩn hóa điểm đánh giá SM-2 về khoảng nguyên [0, 5]."""
    try:
        q_val = float(quality)
        if math.isnan(q_val) or math.isinf(q_val):
            return 0
        return max(0, min(5, int(round(q_val))))
    except (ValueError, TypeError):
        return 0


def _compute_elapsed_days(last_reviewed_at: Any, now_utc: datetime) -> float:
    """Tính số ngày đã trôi qua từ lần ôn trước (0.0 nếu chưa từng ôn hoặc dữ liệu không hợp lệ)."""
    if not last_reviewed_at or not isinstance(last_reviewed_at, str):
        return 0.0
    try:
        last_dt = datetime.fromisoformat(last_reviewed_at)
        if last_dt.tzinfo is None:
            last_dt = last_dt.replace(tzinfo=timezone.utc)
        return max(0.0, (now_utc - last_dt).total_seconds() / 86400.0)
    except (ValueError, TypeError):
        return 0.0

def get_connection(db_path: Optional[str] = None):
    """Tạo kết nối SQLite có cấu hình an toàn."""
    effective_path = db_path if db_path is not None else get_effective_db_path()
    conn = sqlite3.connect(effective_path, timeout=20.0)
    try:
        conn.execute("PRAGMA foreign_keys = ON;")
        conn.execute("PRAGMA synchronous = NORMAL;")
        conn.execute("PRAGMA temp_store = MEMORY;")
        conn.row_factory = sqlite3.Row
    except Exception:
        conn.close()
        raise
    return conn

@contextmanager
def get_db_context(write: bool = False, db_path: Optional[str] = None):
    """
    Context manager an toàn cho kết nối và transaction SQLite:
    - Tự động đóng kết nối (conn.close) trong finally để ngăn chặn triệt để Connection Leak.
    - Với write=True: Dùng BEGIN IMMEDIATE để ngăn chặn Deadlock giữa nhiều luồng ghi.
    - Tự động commit khi thành công, rollback khi xảy ra lỗi.
    """
    conn = get_connection(db_path=db_path)
    try:
        if write:
            conn.execute("BEGIN IMMEDIATE;")
        yield conn
        if write:
            conn.commit()
            active_uid = current_user_id.get()
            if active_uid is not None:
                try:
                    import app.hf_sync as hf_sync
                    hf_sync.mark_user_dirty(active_uid)
                except Exception:
                    pass
    except Exception:
        if write and conn.in_transaction:
            try:
                conn.rollback()
            except Exception as rollback_err:
                logger.error(f"Failed to rollback transaction: {rollback_err}", exc_info=True)
        raise
    finally:
        conn.close()

def init_db(db_path: Optional[str] = None):
    """Khởi tạo các bảng cơ sở dữ liệu, chỉ mục tối ưu và tự động migration nếu cần."""
    target_path = db_path if db_path is not None else get_effective_db_path()
    parent_dir = os.path.dirname(target_path)
    if parent_dir:
        os.makedirs(parent_dir, exist_ok=True)

    # PRAGMAs must be executed outside a transaction in SQLite
    raw_conn = get_connection(db_path=target_path)
    try:
        raw_conn.execute("PRAGMA journal_mode = WAL;")
        raw_conn.execute("PRAGMA synchronous = NORMAL;")
    finally:
        raw_conn.close()

    with get_db_context(write=True, db_path=target_path) as conn:
        cursor = conn.cursor()
        
        # Bảng lưu tài liệu đã tải lên
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS documents (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            filename TEXT NOT NULL,
            file_type TEXT NOT NULL,
            text_content TEXT,
            word_count INTEGER DEFAULT 0,
            created_at TEXT NOT NULL
        )
        """)

        # Bảng lưu danh sách từ vựng và trạng thái học SRS
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS words (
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
            stability REAL DEFAULT 0.0,
            difficulty REAL DEFAULT 5.0,
            lapses INTEGER DEFAULT 0,
            srs_state INTEGER DEFAULT 0,
            last_reviewed_at TEXT DEFAULT '',
            created_at TEXT NOT NULL,
            FOREIGN KEY (document_id) REFERENCES documents(id) ON DELETE SET NULL,
            UNIQUE(word)
        )
        """)

        # Bảng lưu lịch sử các phiên ôn tập
        cursor.execute("""
        CREATE TABLE IF NOT EXISTS review_logs (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            word_id INTEGER NOT NULL,
            quality INTEGER NOT NULL,
            mode TEXT NOT NULL,
            reviewed_at TEXT NOT NULL,
            FOREIGN KEY (word_id) REFERENCES words(id) ON DELETE CASCADE
        )
        """)

        # Chỉ mục tối ưu hóa hiệu năng truy vấn siêu tốc
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_due_date ON words(due_date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_status ON words(status);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_due_date_status ON words(status, due_date);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_doc_id ON words(document_id);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_review_logs_word_id ON review_logs(word_id);")

        # Migration: Tự động bổ sung các cột mới nếu bảng words đã tồn tại từ phiên bản cũ
        cursor.execute("PRAGMA table_info(words);")
        columns = {row["name"] for row in cursor.fetchall()}
        migrations = (
            ("example_vi", "ALTER TABLE words ADD COLUMN example_vi TEXT DEFAULT '';"),
            ("stability", "ALTER TABLE words ADD COLUMN stability REAL DEFAULT 0.0;"),
            ("difficulty", "ALTER TABLE words ADD COLUMN difficulty REAL DEFAULT 5.0;"),
            ("lapses", "ALTER TABLE words ADD COLUMN lapses INTEGER DEFAULT 0;"),
            ("srs_state", "ALTER TABLE words ADD COLUMN srs_state INTEGER DEFAULT 0;"),
            ("last_reviewed_at", "ALTER TABLE words ADD COLUMN last_reviewed_at TEXT DEFAULT '';"),
            ("synonyms", "ALTER TABLE words ADD COLUMN synonyms TEXT DEFAULT '[]';"),
            ("antonyms", "ALTER TABLE words ADD COLUMN antonyms TEXT DEFAULT '[]';"),
            ("exam_refs", "ALTER TABLE words ADD COLUMN exam_refs TEXT DEFAULT '[]';"),
            ("exam_note", "ALTER TABLE words ADD COLUMN exam_note TEXT DEFAULT '';"),
            ("exam_role", "ALTER TABLE words ADD COLUMN exam_role TEXT DEFAULT '';"),
            ("exam_anchor", "ALTER TABLE words ADD COLUMN exam_anchor TEXT DEFAULT '';"),
            ("pos_raw", "ALTER TABLE words ADD COLUMN pos_raw TEXT DEFAULT '';"),
            ("cross_exam_count", "ALTER TABLE words ADD COLUMN cross_exam_count INTEGER DEFAULT 1;"),
        )
        for col_name, ddl_sql in migrations:
            if col_name not in columns:
                cursor.execute(ddl_sql)

        # Migration cho review_logs: bổ sung cột trap_type
        cursor.execute("PRAGMA table_info(review_logs);")
        review_log_columns = {row["name"] for row in cursor.fetchall()}
        if "trap_type" not in review_log_columns:
            cursor.execute("ALTER TABLE review_logs ADD COLUMN trap_type TEXT DEFAULT '';")

        # Chỉ mục trên cột mới phải tạo SAU vòng migration
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_pos_raw ON words(pos_raw);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_review_logs_mode ON review_logs(mode);")
        cursor.execute("CREATE INDEX IF NOT EXISTS idx_words_cross_exam_count ON words(cross_exam_count);")

def save_document(filename: str, file_type: str, text_content: str, word_count: int = 0) -> int:
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()
        cursor.execute("""
            INSERT INTO documents (filename, file_type, text_content, word_count, created_at)
            VALUES (?, ?, ?, ?, ?)
        """, (filename, file_type, text_content, word_count, now_iso))
        return cursor.lastrowid

def save_words(document_id: Optional[int], words_data: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    if not words_data:
        return []
    now_iso = datetime.now(timezone.utc).isoformat()
    
    valid_words = []
    word_set = set()
    for item in words_data:
        word = (item.get("word") or "").strip().lower()
        if not word or word in word_set:
            continue
        word_set.add(word)
        ipa = item.get("ipa") or ""
        pos = item.get("pos") or ""
        meaning_vi = item.get("meaning_vi") or ""
        example_sentence = item.get("example_sentence") or ""
        example_vi = item.get("example_vi") or ""
        raw_distractors = item.get("distractors")
        distractors = json.dumps(raw_distractors if isinstance(raw_distractors, list) else [], ensure_ascii=False)
        cefr_level = item.get("cefr_level") or "B1"
        valid_words.append((
            document_id, word, ipa, pos, meaning_vi, example_sentence, example_vi,
            distractors, cefr_level, now_iso, now_iso
        ))

    if not valid_words:
        return []

    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.executemany("""
            INSERT INTO words (
                document_id, word, ipa, pos, meaning_vi, example_sentence, example_vi,
                distractors, cefr_level, interval, repetitions, ease_factor,
                due_date, status, created_at
            ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 2.5, ?, 'new', ?)
            ON CONFLICT(word) DO UPDATE SET
                meaning_vi = CASE WHEN excluded.meaning_vi != '' AND excluded.meaning_vi != excluded.word THEN excluded.meaning_vi ELSE words.meaning_vi END,
                ipa = CASE WHEN excluded.ipa != '' AND excluded.ipa != '/' || excluded.word || '/' THEN excluded.ipa ELSE words.ipa END,
                pos = CASE WHEN excluded.pos != '' AND excluded.pos != 'vocabulary' THEN excluded.pos ELSE words.pos END,
                example_sentence = CASE WHEN words.example_sentence = '' OR words.example_sentence IS NULL THEN excluded.example_sentence ELSE words.example_sentence END,
                example_vi = CASE WHEN words.example_vi = '' OR words.example_vi IS NULL THEN excluded.example_vi ELSE words.example_vi END,
                distractors = CASE WHEN excluded.distractors != '[]' AND excluded.distractors != 'null' THEN excluded.distractors ELSE words.distractors END
        """, valid_words)

        saved_words = []
        word_names = [v[1] for v in valid_words]
        for i in range(0, len(word_names), 500):
            chunk = word_names[i:i + 500]
            placeholders = ",".join(["?"] * len(chunk))
            cursor.execute(f"SELECT * FROM words WHERE word IN ({placeholders})", chunk)
            for row in cursor.fetchall():
                saved_words.append(_hydrate_word_row(row))

        return saved_words


def _merge_ci_unique(existing: List[str], incoming: List[str]) -> List[str]:
    """Union two string lists preserving order and deduplicating case-insensitively."""
    seen = set()
    merged: List[str] = []
    for item in list(existing or []) + list(incoming or []):
        s = str(item or "").strip()
        if not s:
            continue
        sl = s.lower()
        if sl not in seen:
            seen.add(sl)
            merged.append(s)
    return merged


def _merge_exam_refs(existing_refs: List[Dict[str, Any]], incoming_refs: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """Union exam_refs by (deck, section) without duplicating elements."""
    by_key: Dict[tuple, Dict[str, Any]] = {}
    order: List[tuple] = []

    def _add(ref: Dict[str, Any]) -> None:
        if not isinstance(ref, dict):
            return
        deck = str(ref.get("deck") or "").strip()
        if not deck:
            return
        section = str(ref.get("section") or "").strip()
        key = (deck, section)
        if key not in by_key:
            order.append(key)
            copy_ref = dict(ref)
            copy_ref["deck"] = deck
            copy_ref["section"] = section
            copy_ref["questions"] = _merge_ci_unique([], ref.get("questions") or [])
            copy_ref["also_in"] = _merge_ci_unique([], ref.get("also_in") or [])
            by_key[key] = copy_ref
        else:
            cur = by_key[key]
            cur["questions"] = _merge_ci_unique(cur.get("questions") or [], ref.get("questions") or [])
            cur["also_in"] = _merge_ci_unique(cur.get("also_in") or [], ref.get("also_in") or [])
            for field in ("deck_label", "section_label", "location"):
                if not cur.get(field) and ref.get(field):
                    cur[field] = ref[field]
            if cur.get("source_doc_id") is None and ref.get("source_doc_id") is not None:
                cur["source_doc_id"] = ref["source_doc_id"]
            if not cur.get("enriched") and ref.get("enriched"):
                cur["enriched"] = ref["enriched"]

    for r in existing_refs or []:
        _add(r)
    for r in incoming_refs or []:
        _add(r)

    return [by_key[k] for k in order]


def _compute_cross_exam_count(exam_refs: List[Dict[str, Any]]) -> int:
    """Count distinct decks across ref.deck and ref.also_in."""
    decks = set()
    for ref in exam_refs or []:
        if not isinstance(ref, dict):
            continue
        d = str(ref.get("deck") or "").strip()
        if d:
            decks.add(d)
        for other in ref.get("also_in") or []:
            o = str(other or "").strip()
            if o:
                decks.add(o)
    return max(1, len(decks))


def save_exam_words(document_id: Optional[int], entries: List[Dict[str, Any]]) -> List[Dict[str, Any]]:
    """
    Lưu danh sách từ vựng từ bộ nhập có cấu trúc trong một transaction duy nhất.
    - Từ mới: INSERT đầy đủ cột cũ (giá trị mặc định như save_words) + cột mới.
    - Từ đã tồn tại: hợp nhất exam_refs theo (deck, section), hợp nhất synonyms/antonyms,
      tính lại cross_exam_count, chỉ điền các trường văn bản đang rỗng và tuyệt đối không đổi SRS.
    """
    if not entries:
        return []

    now_iso = datetime.now(timezone.utc).isoformat()
    processed_words: List[str] = []
    seen_words = set()

    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        for entry in entries:
            if not isinstance(entry, dict):
                continue
            word = (entry.get("word") or "").strip().lower()
            if not word:
                continue

            ipa = (entry.get("ipa") or "").strip()
            pos = (entry.get("pos") or "").strip()
            pos_raw = (entry.get("pos_raw") or "").strip()
            meaning_vi = (entry.get("meaning_vi") or "").strip()
            example_sentence = (entry.get("example_sentence") or "").strip()
            example_vi = (entry.get("example_vi") or "").strip()
            cefr_level = (entry.get("cefr_level") or "B1").strip() or "B1"
            exam_note = (entry.get("exam_note") or "").strip()
            exam_role = (entry.get("exam_role") or "").strip()
            exam_anchor = (entry.get("exam_anchor") or "").strip().lower()
            raw_distractors = entry.get("distractors")
            distractors_list = raw_distractors if isinstance(raw_distractors, list) else []
            raw_syns = entry.get("synonyms") if isinstance(entry.get("synonyms"), list) else []
            raw_ants = entry.get("antonyms") if isinstance(entry.get("antonyms"), list) else []

            incoming_refs: List[Dict[str, Any]] = []
            for ref in (entry.get("exam_refs") or []):
                if isinstance(ref, dict):
                    rcopy = dict(ref)
                    if document_id is not None and rcopy.get("source_doc_id") is None:
                        rcopy["source_doc_id"] = document_id
                    incoming_refs.append(rcopy)

            cursor.execute("SELECT * FROM words WHERE word = ?", (word,))
            existing_row = cursor.fetchone()

            if existing_row is None:
                merged_refs = _merge_exam_refs([], incoming_refs)
                merged_syns = _merge_ci_unique([], raw_syns)
                merged_ants = _merge_ci_unique([], raw_ants)
                cross_count = _compute_cross_exam_count(merged_refs)

                cursor.execute("""
                    INSERT INTO words (
                        document_id, word, ipa, pos, meaning_vi, example_sentence, example_vi,
                        distractors, cefr_level, interval, repetitions, ease_factor,
                        due_date, status, created_at,
                        synonyms, antonyms, exam_refs, exam_note, exam_role, exam_anchor,
                        pos_raw, cross_exam_count
                    ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, 1, 0, 2.5, ?, 'new', ?, ?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    document_id,
                    word,
                    ipa,
                    pos,
                    meaning_vi,
                    example_sentence,
                    example_vi,
                    json.dumps(distractors_list, ensure_ascii=False),
                    cefr_level,
                    now_iso,
                    now_iso,
                    json.dumps(merged_syns, ensure_ascii=False),
                    json.dumps(merged_ants, ensure_ascii=False),
                    json.dumps(merged_refs, ensure_ascii=False),
                    exam_note,
                    exam_role,
                    exam_anchor,
                    pos_raw,
                    cross_count,
                ))
            else:
                cur = dict(existing_row)
                cur_refs = safe_json_loads(cur.get("exam_refs"))
                cur_syns = safe_json_loads(cur.get("synonyms"))
                cur_ants = safe_json_loads(cur.get("antonyms"))
                cur_distractors = safe_json_loads(cur.get("distractors"))

                merged_refs = _merge_exam_refs(cur_refs, incoming_refs)
                merged_syns = _merge_ci_unique(cur_syns, raw_syns)
                merged_ants = _merge_ci_unique(cur_ants, raw_ants)
                cross_count = _compute_cross_exam_count(merged_refs)

                new_meaning_vi = cur.get("meaning_vi") or meaning_vi
                new_ipa = cur.get("ipa") or ipa
                new_pos = cur.get("pos") or pos
                new_example = cur.get("example_sentence") or example_sentence
                new_example_vi = cur.get("example_vi") or example_vi
                new_exam_note = cur.get("exam_note") or exam_note
                new_exam_role = cur.get("exam_role") or exam_role
                new_exam_anchor = cur.get("exam_anchor") or exam_anchor
                new_pos_raw = cur.get("pos_raw") or pos_raw
                new_distractors = cur_distractors if cur_distractors else distractors_list

                cursor.execute("""
                    UPDATE words
                    SET meaning_vi = ?,
                        ipa = ?,
                        pos = ?,
                        example_sentence = ?,
                        example_vi = ?,
                        distractors = ?,
                        synonyms = ?,
                        antonyms = ?,
                        exam_refs = ?,
                        exam_note = ?,
                        exam_role = ?,
                        exam_anchor = ?,
                        pos_raw = ?,
                        cross_exam_count = ?
                    WHERE id = ?
                """, (
                    new_meaning_vi,
                    new_ipa,
                    new_pos,
                    new_example,
                    new_example_vi,
                    json.dumps(new_distractors, ensure_ascii=False),
                    json.dumps(merged_syns, ensure_ascii=False),
                    json.dumps(merged_ants, ensure_ascii=False),
                    json.dumps(merged_refs, ensure_ascii=False),
                    new_exam_note,
                    new_exam_role,
                    new_exam_anchor,
                    new_pos_raw,
                    cross_count,
                    cur["id"],
                ))

            if word not in seen_words:
                seen_words.add(word)
                processed_words.append(word)

        by_word: Dict[str, Dict[str, Any]] = {}
        for i in range(0, len(processed_words), 500):
            chunk = processed_words[i:i + 500]
            placeholders = ",".join(["?"] * len(chunk))
            cursor.execute(f"SELECT * FROM words WHERE word IN ({placeholders})", chunk)
            for row in cursor.fetchall():
                hydrated = _hydrate_word_row(row)
                by_word[hydrated["word"]] = hydrated

        return [by_word[w] for w in processed_words if w in by_word]

_PHRASE9_POS_RAW = ("n.p", "phr.v", "idiom", "adj.p", "v.p")


def _append_exam_filter_clauses(
    query: str,
    params: list,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
) -> tuple[str, list]:
    """Append parameterized Smart Deck SQL filter clauses."""
    if deck and section:
        query += (
            " AND json_valid(words.exam_refs) = 1"
            " AND EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid(words.exam_refs) = 1 THEN words.exam_refs ELSE '[]' END) j"
            " WHERE json_extract(j.value, '$.deck') = ? AND json_extract(j.value, '$.section') = ?)"
        )
        params.extend([deck, section])
    elif deck:
        query += (
            " AND json_valid(words.exam_refs) = 1"
            " AND EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid(words.exam_refs) = 1 THEN words.exam_refs ELSE '[]' END) j"
            " WHERE json_extract(j.value, '$.deck') = ?)"
        )
        params.append(deck)
    elif section:
        query += (
            " AND json_valid(words.exam_refs) = 1"
            " AND EXISTS (SELECT 1 FROM json_each(CASE WHEN json_valid(words.exam_refs) = 1 THEN words.exam_refs ELSE '[]' END) j"
            " WHERE json_extract(j.value, '$.section') = ?)"
        )
        params.append(section)

    if group == "phrase9":
        query += " AND pos_raw IN (?, ?, ?, ?, ?)"
        params.extend(_PHRASE9_POS_RAW)

    if cross_only:
        query += " AND cross_exam_count > 1"

    return query, params


def get_all_words(
    filter_status: Optional[str] = None,
    search: Optional[str] = None,
    limit: Optional[int] = None,
    offset: int = 0,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
) -> List[Dict[str, Any]]:
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        query = "SELECT * FROM words WHERE 1=1"
        params = []

        if filter_status and filter_status != "all":
            query += " AND status = ?"
            params.append(filter_status)

        if search:
            escaped_search = re.sub(r'([%_\\])', r'\\\1', search.strip())
            query += " AND (word LIKE ? ESCAPE '\\' OR meaning_vi LIKE ? ESCAPE '\\')"
            params.extend([f"%{escaped_search}%", f"%{escaped_search}%"])

        query, params = _append_exam_filter_clauses(
            query, params, deck=deck, section=section, group=group, cross_only=cross_only
        )

        query += " ORDER BY id DESC"
        if limit is not None and limit > 0:
            query += " LIMIT ? OFFSET ?"
            params.extend([limit, max(0, offset)])

        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [_hydrate_word_row(r) for r in rows]

def count_words(
    filter_status: Optional[str] = None,
    search: Optional[str] = None,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
) -> int:
    """Đếm tổng số từ vựng phù hợp với bộ lọc bằng câu lệnh SQL COUNT(*) hiệu năng cao."""
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        query = "SELECT COUNT(*) FROM words WHERE 1=1"
        params = []

        if filter_status and filter_status != "all":
            query += " AND status = ?"
            params.append(filter_status)

        if search:
            escaped_search = re.sub(r'([%_\\])', r'\\\1', search.strip())
            query += " AND (word LIKE ? ESCAPE '\\' OR meaning_vi LIKE ? ESCAPE '\\')"
            params.extend([f"%{escaped_search}%", f"%{escaped_search}%"])

        query, params = _append_exam_filter_clauses(
            query, params, deck=deck, section=section, group=group, cross_only=cross_only
        )

        cursor.execute(query, params)
        row = cursor.fetchone()
        return row[0] if row else 0

def check_words_saved_status(word_list: List[str]) -> Dict[str, Dict[str, Any]]:
    """Kiểm tra nhanh trạng thái lưu của danh sách từ O(N) mà không cần nạp toàn bộ DB."""
    if not word_list:
        return {}
    cleaned_words = list({w.strip().lower() for w in word_list if w and w.strip()})
    if not cleaned_words:
        return {}
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        res = {}
        for i in range(0, len(cleaned_words), 500):
            chunk = cleaned_words[i:i + 500]
            placeholders = ",".join(["?"] * len(chunk))
            cursor.execute(f"SELECT id, word, status FROM words WHERE word IN ({placeholders})", chunk)
            for row in cursor.fetchall():
                res[row["word"].lower()] = {"id": row["id"], "status": row["status"]}
        return res

def get_due_words(
    limit: int = 50,
    deck: Optional[str] = None,
    section: Optional[str] = None,
    group: Optional[str] = None,
    cross_only: bool = False,
) -> List[Dict[str, Any]]:
    """Lấy danh sách các từ đã đến hạn ôn tập theo thuật toán SRS."""
    limit = max(1, min(500, int(limit or 50)))
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()
        query = "SELECT * FROM words WHERE (due_date <= ? OR status = 'new')"
        params: list = [now_iso]
        query, params = _append_exam_filter_clauses(
            query, params, deck=deck, section=section, group=group, cross_only=cross_only
        )
        query += " ORDER BY CASE WHEN status != 'new' THEN 0 ELSE 1 END, due_date ASC LIMIT ?"
        params.append(limit)
        cursor.execute(query, params)
        rows = cursor.fetchall()
        return [_hydrate_word_row(r) for r in rows]


def get_decks_tree() -> Dict[str, Any]:
    """Sinh động cây deck/section cùng tiến độ học, số từ trap_ready, phrase9 và cross_exam."""
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()

        cursor.execute("""
            SELECT
                json_extract(j.value, '$.deck') AS deck,
                COALESCE(NULLIF(MAX(json_extract(j.value, '$.deck_label')), ''), json_extract(j.value, '$.deck')) AS label,
                MIN(w.id) AS first_id,
                COUNT(DISTINCT w.id) AS total,
                COUNT(DISTINCT CASE WHEN w.status = 'new' THEN w.id END) AS new_cnt,
                COUNT(DISTINCT CASE WHEN w.status = 'learning' THEN w.id END) AS learning_cnt,
                COUNT(DISTINCT CASE WHEN w.status = 'mastered' THEN w.id END) AS mastered_cnt,
                COUNT(DISTINCT CASE WHEN json_valid(w.synonyms) = 1 AND json_array_length(w.synonyms) > 0 AND json_valid(w.antonyms) = 1 AND json_array_length(w.antonyms) > 0 THEN w.id END) AS trap_ready
            FROM words w, json_each(CASE WHEN json_valid(w.exam_refs) = 1 THEN w.exam_refs ELSE '[]' END) j
            WHERE json_valid(w.exam_refs) = 1
              AND COALESCE(json_extract(j.value, '$.deck'), '') != ''
            GROUP BY deck
            ORDER BY first_id ASC
        """)
        deck_rows = cursor.fetchall()

        cursor.execute("""
            SELECT
                json_extract(j.value, '$.deck') AS deck,
                json_extract(j.value, '$.section') AS section,
                COALESCE(NULLIF(MAX(json_extract(j.value, '$.section_label')), ''), json_extract(j.value, '$.section')) AS label,
                MIN(w.id) AS first_id,
                COUNT(DISTINCT w.id) AS total,
                COUNT(DISTINCT CASE WHEN w.status = 'new' THEN w.id END) AS new_cnt,
                COUNT(DISTINCT CASE WHEN w.status = 'learning' THEN w.id END) AS learning_cnt,
                COUNT(DISTINCT CASE WHEN w.status = 'mastered' THEN w.id END) AS mastered_cnt
            FROM words w, json_each(CASE WHEN json_valid(w.exam_refs) = 1 THEN w.exam_refs ELSE '[]' END) j
            WHERE json_valid(w.exam_refs) = 1
              AND COALESCE(json_extract(j.value, '$.deck'), '') != ''
              AND COALESCE(json_extract(j.value, '$.section'), '') != ''
            GROUP BY deck, section
            ORDER BY first_id ASC
        """)
        sec_rows = cursor.fetchall()

        sections_by_deck: Dict[str, List[Dict[str, Any]]] = {}
        for sr in sec_rows:
            d_slug = sr["deck"]
            sections_by_deck.setdefault(d_slug, []).append({
                "section": sr["section"],
                "label": sr["label"] or sr["section"],
                "total": int(sr["total"] or 0),
                "new": int(sr["new_cnt"] or 0),
                "learning": int(sr["learning_cnt"] or 0),
                "mastered": int(sr["mastered_cnt"] or 0),
            })

        decks = []
        for dr in deck_rows:
            d_slug = dr["deck"]
            decks.append({
                "deck": d_slug,
                "label": dr["label"] or d_slug,
                "total": int(dr["total"] or 0),
                "new": int(dr["new_cnt"] or 0),
                "learning": int(dr["learning_cnt"] or 0),
                "mastered": int(dr["mastered_cnt"] or 0),
                "trap_ready": int(dr["trap_ready"] or 0),
                "sections": sections_by_deck.get(d_slug, []),
            })

        p9_params = list(_PHRASE9_POS_RAW) * 4
        cursor.execute("""
            SELECT
                COUNT(CASE WHEN pos_raw IN (?, ?, ?, ?, ?) THEN 1 END) AS p9_total,
                COUNT(CASE WHEN pos_raw IN (?, ?, ?, ?, ?) AND status = 'new' THEN 1 END) AS p9_new,
                COUNT(CASE WHEN pos_raw IN (?, ?, ?, ?, ?) AND status = 'learning' THEN 1 END) AS p9_learning,
                COUNT(CASE WHEN pos_raw IN (?, ?, ?, ?, ?) AND status = 'mastered' THEN 1 END) AS p9_mastered,
                COUNT(CASE WHEN cross_exam_count > 1 THEN 1 END) AS cx_total,
                COUNT(CASE WHEN cross_exam_count > 1 AND status = 'new' THEN 1 END) AS cx_new,
                COUNT(CASE WHEN cross_exam_count > 1 AND status = 'learning' THEN 1 END) AS cx_learning,
                COUNT(CASE WHEN cross_exam_count > 1 AND status = 'mastered' THEN 1 END) AS cx_mastered
            FROM words
        """, p9_params)
        agg = cursor.fetchone()

        return {
            "decks": decks,
            "phrase9": {
                "total": int(agg["p9_total"] or 0) if agg else 0,
                "new": int(agg["p9_new"] or 0) if agg else 0,
                "learning": int(agg["p9_learning"] or 0) if agg else 0,
                "mastered": int(agg["p9_mastered"] or 0) if agg else 0,
            },
            "cross_exam": {
                "total": int(agg["cx_total"] or 0) if agg else 0,
                "new": int(agg["cx_new"] or 0) if agg else 0,
                "learning": int(agg["cx_learning"] or 0) if agg else 0,
                "mastered": int(agg["cx_mastered"] or 0) if agg else 0,
            },
        }

def update_srs_review(word_id: int, quality: int, mode: str = "flashcard", trap_type: str = "") -> Dict[str, Any]:
    """Cập nhật trạng thái nhớ từ sau một lượt ôn tập: FSRS lập lịch duy nhất (interval/due_date), giữ cột SM-2 tương thích ngược."""
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM words WHERE id = ?", (word_id,))
        row = cursor.fetchone()
        if not row:
            raise ValueError("Word not found")

        w = dict(row)
        quality_int = _normalize_quality(quality)
        now_utc = datetime.now(timezone.utc)
        now_iso = now_utc.isoformat()
        elapsed_days = _compute_elapsed_days(w.get("last_reviewed_at"), now_utc)

        sm2_result = calculate_sm2(
            quality=quality_int,
            repetitions=w["repetitions"],
            ease_factor=w["ease_factor"],
            interval=w["interval"],
            elapsed_days=elapsed_days,
        )

        # Logic cập nhật trạng thái chuẩn: Chỉ giáng cấp khi trả lời SAI (quality < 3)
        if quality_int < 3:
            new_status = "learning"
        elif w.get("status") == "mastered" or (sm2_result["repetitions"] >= 5 and quality_int >= 4):
            new_status = "mastered"
        else:
            new_status = "learning"

        # Ánh xạ quality SM-2 (0-5) sang FSRSRating
        if quality_int <= 2:
            fsrs_rating = FSRSRating.AGAIN
        elif quality_int == 3:
            fsrs_rating = FSRSRating.HARD
        elif quality_int == 4:
            fsrs_rating = FSRSRating.GOOD
        else:
            fsrs_rating = FSRSRating.EASY

        raw_state = w.get("srs_state")
        if raw_state is None or (raw_state == 0 and w.get("status") != "new"):
            if w.get("status") == "mastered":
                current_state = CardState.REVIEW
            elif w.get("status") == "learning":
                current_state = CardState.LEARNING
            else:
                current_state = CardState.NEW
        else:
            current_state = raw_state

        fsrs_result = FSRSEngine().evaluate(
            rating=fsrs_rating,
            state=current_state,
            stability=float(w.get("stability") or 0.0),
            difficulty=float(w.get("difficulty") if w.get("difficulty") is not None else 5.0),
            elapsed_days=elapsed_days,
            lapses=int(w.get("lapses") or 0),
            fuzz=False,
            now=now_utc,
        )

        cursor.execute("""
            UPDATE words
            SET interval = ?,
                repetitions = ?,
                ease_factor = ?,
                due_date = ?,
                status = ?,
                stability = ?,
                difficulty = ?,
                lapses = ?,
                srs_state = ?,
                last_reviewed_at = ?
            WHERE id = ?
        """, (
            fsrs_result.interval,
            sm2_result["repetitions"],
            sm2_result["ease_factor"],
            fsrs_result.due_date,
            new_status,
            fsrs_result.stability,
            fsrs_result.difficulty,
            fsrs_result.lapses,
            int(fsrs_result.state),
            now_iso,
            word_id
        ))

        # Ghi log lịch sử ôn tập
        cursor.execute("""
            INSERT INTO review_logs (word_id, quality, mode, reviewed_at, trap_type)
            VALUES (?, ?, ?, ?, ?)
        """, (word_id, quality_int, mode or "flashcard", now_iso, trap_type or ""))

        cursor.execute("SELECT * FROM words WHERE id = ?", (word_id,))
        updated_row = _hydrate_word_row(cursor.fetchone())
        updated_row["retrievability"] = fsrs_result.retrievability
        updated_row["is_leech"] = fsrs_result.is_leech
        updated_row["fsrs_interval"] = fsrs_result.interval
        return updated_row

def get_stats() -> Dict[str, Any]:
    """Thống kê tổng quan hiệu năng cao với một câu truy vấn tổng hợp duy nhất."""
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        now_iso = datetime.now(timezone.utc).isoformat()

        cursor.execute("""
            SELECT
                COUNT(*) as total_words,
                COUNT(CASE WHEN status = 'new' THEN 1 END) as new_words,
                COUNT(CASE WHEN status = 'learning' THEN 1 END) as learning_words,
                COUNT(CASE WHEN status = 'mastered' THEN 1 END) as mastered_words,
                COUNT(CASE WHEN due_date <= ? AND status != 'new' THEN 1 END) as reviews_due,
                (SELECT COUNT(*) FROM review_logs) as total_reviews,
                (SELECT COUNT(*) FROM documents) as total_documents
            FROM words
        """, (now_iso,))
        row = dict(cursor.fetchone())
        session_due = row["reviews_due"] if row["reviews_due"] > 0 else min(20, row["new_words"])
        row["due_reviews"] = session_due
        return row


def get_trap_reversal_rate() -> float:
    """Tính tỉ lệ dính bẫy đảo chiều (trap_type='reversal' / tổng log trap). Trả 0.0 nếu chưa có."""
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        cursor.execute("""
            SELECT
                COUNT(CASE WHEN trap_type = ? THEN 1 END) AS rev_cnt,
                COUNT(*) AS total_trap
            FROM review_logs
            WHERE mode LIKE ?
        """, ("reversal", "trap_%"))
        row = cursor.fetchone()
        if not row or not row["total_trap"]:
            return 0.0
        return round(float(row["rev_cnt"]) / float(row["total_trap"]), 4)


def enrich_word_thesaurus(
    word_id: int,
    deck: str,
    synonyms: List[str],
    antonyms: List[str],
) -> bool:
    """
    Chỉ ghi synonyms/antonyms vào cột đang rỗng của từ, đồng thời gắn 'enriched': 'thesaurus'
    vào phần tử exam_refs ứng với `deck`.
    """
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT synonyms, antonyms, exam_refs FROM words WHERE id = ?", (word_id,))
        row = cursor.fetchone()
        if not row:
            return False

        cur_syns = safe_json_loads(row["synonyms"])
        cur_ants = safe_json_loads(row["antonyms"])
        cur_refs = safe_json_loads(row["exam_refs"])

        updated_syns = cur_syns if cur_syns else _merge_ci_unique([], synonyms)
        updated_ants = cur_ants if cur_ants else _merge_ci_unique([], antonyms)

        if updated_syns == cur_syns and updated_ants == cur_ants:
            return False

        new_refs = []
        for ref in cur_refs:
            if isinstance(ref, dict):
                rc = dict(ref)
                if rc.get("deck") == deck:
                    rc["enriched"] = "thesaurus"
                new_refs.append(rc)
            else:
                new_refs.append(ref)

        cursor.execute("""
            UPDATE words
            SET synonyms = ?,
                antonyms = ?,
                exam_refs = ?
            WHERE id = ?
        """, (
            json.dumps(updated_syns, ensure_ascii=False),
            json.dumps(updated_ants, ensure_ascii=False),
            json.dumps(new_refs, ensure_ascii=False),
            word_id,
        ))
        return True

def delete_word_by_id(word_id: int) -> bool:
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM review_logs WHERE word_id = ?", (word_id,))
        cursor.execute("DELETE FROM words WHERE id = ?", (word_id,))
        return cursor.rowcount > 0

def clear_all_words_db():
    """Xóa sạch toàn bộ từ vựng và nhật ký ôn tập trong database."""
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("DELETE FROM review_logs")
        cursor.execute("DELETE FROM words")

def get_all_documents() -> List[Dict[str, Any]]:
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, filename, file_type, word_count, created_at FROM documents ORDER BY id DESC")
        return [dict(r) for r in cursor.fetchall()]

def get_document_by_id(doc_id: int) -> Optional[Dict[str, Any]]:
    with get_db_context(write=False) as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT * FROM documents WHERE id = ?", (doc_id,))
        row = cursor.fetchone()
        return dict(row) if row else None

def delete_document_by_id(doc_id: int) -> bool:
    """Xóa một tài liệu và gỡ liên kết từ vựng, bảo toàn từ vựng và lịch sử ôn tập của người học."""
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE words SET document_id = NULL WHERE document_id = ?", (doc_id,))
        cursor.execute("DELETE FROM documents WHERE id = ?", (doc_id,))
        return cursor.rowcount > 0

def clear_all_documents_db():
    """Xóa sạch toàn bộ tài liệu đã tải lên trong database."""
    with get_db_context(write=True) as conn:
        cursor = conn.cursor()
        cursor.execute("UPDATE words SET document_id = NULL")
        cursor.execute("DELETE FROM documents")
