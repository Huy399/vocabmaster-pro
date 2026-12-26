"""Persistent per-user SQLite & uploads sync backed by a private Hugging Face Dataset repo.

Activates ONLY when both `HF_DATA_REPO` (e.g. `username/vocabmaster-data`) and `HF_TOKEN`
are set in the environment. When unset (local dev, GCE with Persistent Disk, pytest),
every entry point is a fast no-op with zero external network calls.
"""

import logging
import os
import shutil
import sqlite3
import tempfile
import threading
import time
from typing import Optional

import app.database as app_db

logger = logging.getLogger(__name__)

os.environ.setdefault("HF_HOME", os.path.join(tempfile.gettempdir(), "hf_home"))

_STATE_LOCK = threading.Lock()
_FLUSH_LOCK = threading.Lock()
_DIRTY_UIDS: set[str] = set()
_STOP_EVENT: Optional[threading.Event] = None
_WORKER_THREAD: Optional[threading.Thread] = None

_DEFAULT_SYNC_INTERVAL = 60.0
_MIN_SYNC_INTERVAL = 15.0
_MAX_SYNC_INTERVAL = 3600.0


def get_hf_data_repo() -> str:
    return (os.environ.get("HF_DATA_REPO") or "").strip()


def get_hf_token() -> str:
    return (os.environ.get("HF_TOKEN") or "").strip()


def is_hf_sync_enabled() -> bool:
    return bool(get_hf_data_repo() and get_hf_token())


def get_sync_interval_sec() -> float:
    raw = (os.environ.get("HF_SYNC_INTERVAL_SEC") or "").strip()
    if not raw:
        return _DEFAULT_SYNC_INTERVAL
    try:
        val = float(raw)
        return max(_MIN_SYNC_INTERVAL, min(_MAX_SYNC_INTERVAL, val))
    except ValueError:
        return _DEFAULT_SYNC_INTERVAL


def mark_user_dirty(uid: Optional[str]) -> None:
    """Mark a validated user UID as having pending writes to sync to HF Dataset."""
    if not uid or not is_hf_sync_enabled():
        return
    try:
        safe_uid = app_db.validate_user_id(uid)
    except ValueError:
        return
    with _STATE_LOCK:
        _DIRTY_UIDS.add(safe_uid)


def _snapshot_sqlite_online(src_db: str, dst_db: str) -> None:
    """Create a WAL-safe consistent SQLite backup using sqlite3.Connection.backup()."""
    os.makedirs(os.path.dirname(dst_db), exist_ok=True)
    src_conn = sqlite3.connect(src_db, timeout=20.0)
    try:
        dst_conn = sqlite3.connect(dst_db)
        try:
            src_conn.backup(dst_conn)
            dst_conn.execute("PRAGMA journal_mode=DELETE;")
            dst_conn.commit()
        finally:
            dst_conn.close()
    finally:
        src_conn.close()


def _verify_sqlite_integrity(db_path: str) -> bool:
    try:
        conn = sqlite3.connect(db_path, timeout=10.0)
        try:
            row = conn.execute("PRAGMA integrity_check;").fetchone()
            return bool(row and str(row[0]).lower() == "ok")
        finally:
            conn.close()
    except Exception:
        return False


def _download_dataset_snapshot(repo_id: str, token: str, local_dir: str) -> None:
    """Wrapper around huggingface_hub.snapshot_download for clean unit-test mocking."""
    from huggingface_hub import snapshot_download

    snapshot_download(
        repo_id=repo_id,
        repo_type="dataset",
        local_dir=local_dir,
        token=token,
        allow_patterns=["users/**"],
    )


def _upload_dataset_folder(
    repo_id: str,
    token: str,
    folder_path: str,
    delete_patterns: list[str],
    commit_message: str,
) -> None:
    """Wrapper around HfApi.upload_folder for clean unit-test mocking."""
    from huggingface_hub import HfApi

    api = HfApi(token=token)
    api.upload_folder(
        repo_id=repo_id,
        repo_type="dataset",
        folder_path=folder_path,
        path_in_repo=".",
        delete_patterns=delete_patterns,
        commit_message=commit_message,
    )


def restore_from_hf() -> int:
    """Download per-user SQLite DBs & uploads from the private HF Dataset on startup.

    Returns the number of users restored. Never raises on an empty repo or transient error.
    """
    if not is_hf_sync_enabled():
        return 0

    repo_id = get_hf_data_repo()
    token = get_hf_token()
    restored_users = 0

    with tempfile.TemporaryDirectory(prefix="vocab_hf_restore_") as tmp_dir:
        try:
            _download_dataset_snapshot(repo_id, token, tmp_dir)
        except Exception as exc:
            logger.warning("HF Dataset restore skipped/failed for %s: %s", repo_id, exc)
            return 0

        remote_users_dir = os.path.join(tmp_dir, "users")
        if not os.path.isdir(remote_users_dir):
            logger.info("HF Dataset %s has no users/ directory yet (fresh start).", repo_id)
            return 0

        for entry in sorted(os.listdir(remote_users_dir)):
            try:
                safe_uid = app_db.validate_user_id(entry)
            except ValueError:
                logger.warning("Skipping unsafe UID directory from HF Dataset: %r", entry)
                continue

            src_user_dir = os.path.join(remote_users_dir, safe_uid)
            if not os.path.isdir(src_user_dir) or os.path.islink(src_user_dir):
                continue

            dst_user_dir = app_db.get_user_data_dir(safe_uid)
            copied_any = False

            src_db = os.path.join(src_user_dir, "vocab.db")
            if os.path.isfile(src_db) and not os.path.islink(src_db):
                if _verify_sqlite_integrity(src_db):
                    dst_db = os.path.join(dst_user_dir, "vocab.db")
                    for suffix in ("-wal", "-shm"):
                        stale = dst_db + suffix
                        if os.path.exists(stale):
                            try:
                                os.remove(stale)
                            except OSError:
                                pass
                    shutil.copy2(src_db, dst_db)
                    copied_any = True
                else:
                    logger.warning("Skipping corrupt vocab.db from HF Dataset for user %s", safe_uid)

            src_uploads = os.path.join(src_user_dir, "uploads")
            if os.path.isdir(src_uploads) and not os.path.islink(src_uploads):
                dst_uploads = os.path.join(dst_user_dir, "uploads")
                os.makedirs(dst_uploads, exist_ok=True)
                for fname in os.listdir(src_uploads):
                    if fname != os.path.basename(fname) or "/" in fname or "\\" in fname or ".." in fname:
                        continue
                    src_f = os.path.join(src_uploads, fname)
                    if os.path.isfile(src_f) and not os.path.islink(src_f):
                        shutil.copy2(src_f, os.path.join(dst_uploads, fname))
                        copied_any = True

            if copied_any:
                restored_users += 1

    logger.info("HF Dataset restore completed for %s: %d user(s) restored.", repo_id, restored_users)
    return restored_users


def flush_dirty_users() -> bool:
    """Atomically snapshot and upload all dirty users' DBs & uploads in one HF commit."""
    if not is_hf_sync_enabled():
        return False

    with _FLUSH_LOCK:
        with _STATE_LOCK:
            if not _DIRTY_UIDS:
                return False
            batch = sorted(_DIRTY_UIDS)
            _DIRTY_UIDS.clear()

        repo_id = get_hf_data_repo()
        token = get_hf_token()

        try:
            with tempfile.TemporaryDirectory(prefix="vocab_hf_sync_") as stage_dir:
                delete_patterns: list[str] = []
                staged_count = 0

                for uid in batch:
                    try:
                        user_dir = app_db.get_user_data_dir(uid)
                    except ValueError:
                        continue

                    stage_user_dir = os.path.join(stage_dir, "users", uid)
                    os.makedirs(stage_user_dir, exist_ok=True)

                    src_db = os.path.join(user_dir, "vocab.db")
                    if os.path.isfile(src_db):
                        _snapshot_sqlite_online(src_db, os.path.join(stage_user_dir, "vocab.db"))
                        staged_count += 1

                    delete_patterns.append(f"users/{uid}/uploads/*")
                    src_uploads = os.path.join(user_dir, "uploads")
                    if os.path.isdir(src_uploads):
                        stage_uploads = os.path.join(stage_user_dir, "uploads")
                        os.makedirs(stage_uploads, exist_ok=True)
                        for fname in os.listdir(src_uploads):
                            if fname.startswith(".tmp_"):
                                continue
                            src_f = os.path.join(src_uploads, fname)
                            if os.path.isfile(src_f) and not os.path.islink(src_f):
                                shutil.copy2(src_f, os.path.join(stage_uploads, fname))
                                staged_count += 1

                if staged_count == 0 and not delete_patterns:
                    return False

                commit_msg = f"sync: backup {len(batch)} user(s) at {int(time.time())}"
                _upload_dataset_folder(
                    repo_id=repo_id,
                    token=token,
                    folder_path=stage_dir,
                    delete_patterns=delete_patterns,
                    commit_message=commit_msg,
                )
                logger.info("HF Dataset sync succeeded for %d user(s).", len(batch))
                return True
        except Exception as exc:
            logger.warning("HF Dataset sync failed (will retry): %s", exc)
            with _STATE_LOCK:
                _DIRTY_UIDS.update(batch)
            return False


def _sync_worker_loop(stop_event: threading.Event, interval_sec: float) -> None:
    while not stop_event.wait(interval_sec):
        flush_dirty_users()


def start_sync_worker() -> None:
    """Start background periodic sync thread when HF sync is enabled."""
    global _STOP_EVENT, _WORKER_THREAD
    if not is_hf_sync_enabled():
        return
    with _STATE_LOCK:
        if _WORKER_THREAD is not None and _WORKER_THREAD.is_alive():
            return
        _STOP_EVENT = threading.Event()
        interval = get_sync_interval_sec()
        _WORKER_THREAD = threading.Thread(
            target=_sync_worker_loop,
            args=(_STOP_EVENT, interval),
            name="hf-dataset-sync",
            daemon=True,
        )
        _WORKER_THREAD.start()
        logger.info("Started HF Dataset sync worker (interval=%.0fs, repo=%s).", interval, get_hf_data_repo())


def stop_sync_worker() -> None:
    """Stop background sync thread and flush any remaining dirty users cleanly."""
    global _STOP_EVENT, _WORKER_THREAD
    with _STATE_LOCK:
        stop_ev = _STOP_EVENT
        worker = _WORKER_THREAD
        _STOP_EVENT = None
        _WORKER_THREAD = None
    if stop_ev is not None:
        stop_ev.set()
    if worker is not None and worker.is_alive():
        worker.join(timeout=5.0)
    if is_hf_sync_enabled():
        flush_dirty_users()
