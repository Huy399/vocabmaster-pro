#!/usr/bin/env bash
# ==============================================================================
# VocabMaster Pro — Safe Per-User SQLite WAL & Uploads Backup to Google Cloud Storage
#
# Nguyên tắc an toàn:
#   - TUYỆT ĐỐI KHÔNG copy trực tiếp file `.db` / `.db-wal` đang mở.
#   - Dùng Python `sqlite3.Connection.backup()` để chụp snapshot nhất quán từng user DB,
#     sau đó chạy `PRAGMA integrity_check` trên từng bản sao trước khi nén `.tar.gz`.
#   - Đẩy lên `gs://$GCS_BACKUP_BUCKET/vocabmaster/` và xoay vòng giữ tối đa
#     `BACKUP_RETENTION_DAYS` (mặc định 14) ngày gần nhất.
#
# Biến môi trường hỗ trợ:
#   GCS_BACKUP_BUCKET    (bắt buộc trừ khi DRY_RUN=1) Tên GCS bucket (không có gs://)
#   VOCAB_DATA_DIR       (tùy chọn) Đường dẫn thư mục dữ liệu chứa `users/`.
#                        Nếu bỏ trống, tự tìm mountpoint của Docker volume `vocab_data`.
#   DOCKER_VOLUME_NAME   (tùy chọn) Tên Docker volume (mặc định tự dò `*vocab_data`).
#   BACKUP_RETENTION_DAYS (tùy chọn, mặc định 14) Số ngày lưu trữ trên GCS.
#   DRY_RUN              (tùy chọn, 0/1) Nếu =1 chỉ tạo archive cục bộ, không tải lên GCS.
#   BACKUP_LOCAL_OUT_DIR (tùy chọn) Nơi giữ file `.tar.gz` khi DRY_RUN=1.
# ==============================================================================
set -euo pipefail
umask 077

log() {
  printf '[%s] [backup_gcs] %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$*"
}

err() {
  printf '[%s] [backup_gcs] ERROR: %s\n' "$(date -u +'%Y-%m-%dT%H:%M:%SZ')" "$*" >&2
}

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PROJECT_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"

# Nạp các biến hợp lệ trong .env nếu tồn tại và chưa được truyền từ môi trường gọi
if [[ -f "${PROJECT_DIR}/.env" ]]; then
  while IFS='=' read -r raw_key raw_val || [[ -n "${raw_key}" ]]; do
    raw_key="${raw_key#"${raw_key%%[![:space:]]*}"}"
    raw_key="${raw_key%"${raw_key##*[![:space:]]}"}"
    [[ -z "${raw_key}" || "${raw_key}" == \#* ]] && continue
    case "${raw_key}" in
      DOMAIN|GCS_BACKUP_BUCKET|BACKUP_RETENTION_DAYS|VOCAB_DATA_DIR|DOCKER_VOLUME_NAME) ;;
      *) continue ;;
    esac
    if [[ -z "${!raw_key+x}" ]]; then
      val="${raw_val%$'\r'}"
      if [[ "${val}" == \"*\" && "${val}" == *\" ]]; then
        val="${val#\"}"
        val="${val%\"}"
      elif [[ "${val}" == \'*\' && "${val}" == *\' ]]; then
        val="${val#\'}"
        val="${val%\'}"
      fi
      export "${raw_key}=${val}"
    fi
  done < "${PROJECT_DIR}/.env"
fi

DRY_RUN="${DRY_RUN:-0}"
BACKUP_RETENTION_DAYS="${BACKUP_RETENTION_DAYS:-14}"
GCS_BACKUP_BUCKET="${GCS_BACKUP_BUCKET:-}"
VOCAB_DATA_DIR="${VOCAB_DATA_DIR:-}"

if [[ "${DRY_RUN}" != "1" ]]; then
  if [[ -z "${GCS_BACKUP_BUCKET}" ]]; then
    err "Thiếu biến môi trường GCS_BACKUP_BUCKET."
    exit 1
  fi
  if ! [[ "${GCS_BACKUP_BUCKET}" =~ ^[a-z0-9][a-z0-9._-]{1,61}[a-z0-9]$ ]]; then
    err "Tên GCS_BACKUP_BUCKET không hợp lệ: '${GCS_BACKUP_BUCKET}'."
    exit 1
  fi
fi

if ! [[ "${BACKUP_RETENTION_DAYS}" =~ ^[0-9]+$ ]] || [[ "${BACKUP_RETENTION_DAYS}" -lt 1 ]]; then
  err "BACKUP_RETENTION_DAYS phải là số nguyên dương (hiện tại: '${BACKUP_RETENTION_DAYS}')."
  exit 1
fi

# Tự dò Docker volume mountpoint nếu VOCAB_DATA_DIR không được chỉ định
if [[ -z "${VOCAB_DATA_DIR}" ]]; then
  if command -v docker >/dev/null 2>&1; then
    VOL_NAME="${DOCKER_VOLUME_NAME:-}"
    if [[ -z "${VOL_NAME}" ]]; then
      VOL_NAME="$(docker volume ls --format '{{.Name}}' | grep -E '(^|_)vocab_data$' | head -n 1 || true)"
    fi
    if [[ -n "${VOL_NAME}" ]]; then
      VOCAB_DATA_DIR="$(docker volume inspect -f '{{ .Mountpoint }}' "${VOL_NAME}")"
    fi
  fi
fi

if [[ -z "${VOCAB_DATA_DIR}" || ! -d "${VOCAB_DATA_DIR}" ]]; then
  err "Không tìm thấy thư mục dữ liệu VOCAB_DATA_DIR ('${VOCAB_DATA_DIR}'). Hãy đặt VOCAB_DATA_DIR hoặc kiểm tra Docker volume."
  exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
  err "Cần python3 để thực hiện sqlite3.Connection.backup()."
  exit 1
fi

TIMESTAMP="$(date -u +'%Y%m%d-%H%M%SZ')"
ARCHIVE_NAME="vocabmaster-backup-${TIMESTAMP}.tar.gz"
WORK_DIR="$(mktemp -d -t vocabmaster-backup-XXXXXX)"
STAGE_DIR="${WORK_DIR}/stage"
mkdir -p "${STAGE_DIR}"

cleanup() {
  rm -rf "${WORK_DIR}"
}
trap cleanup EXIT

log "Bắt đầu snapshot an toàn SQLite WAL từ '${VOCAB_DATA_DIR}'..."

python3 - "${VOCAB_DATA_DIR}" "${STAGE_DIR}" <<'PYEOF'
import os
import shutil
import sqlite3
import sys

src_root = os.path.realpath(sys.argv[1])
dst_root = os.path.realpath(sys.argv[2])
users_src = os.path.join(src_root, "users")

backed_up_dbs = 0
copied_upload_files = 0


def _run_sqlite_backup_in_process(src_db: str, dst_db: str) -> None:
    src_conn = sqlite3.connect(src_db, timeout=30.0)
    dst_conn = sqlite3.connect(dst_db)
    try:
        src_conn.backup(dst_conn, pages=100, sleep=0.05)
        dst_conn.commit()
        check = dst_conn.execute("PRAGMA integrity_check;").fetchone()
        if not check or check[0] != "ok":
            raise RuntimeError(f"integrity_check failed for {src_db}: {check}")
    finally:
        dst_conn.close()
        src_conn.close()


def safe_sqlite_backup(src_db: str, dst_db: str) -> None:
    if os.path.islink(src_db):
        return
    os.makedirs(os.path.dirname(dst_db), exist_ok=True)
    st = os.stat(src_db)
    # When running as root on host against non-root container volume (e.g. uid 10001),
    # drop privileges in a forked child before sqlite3.connect() so WAL/SHM files are
    # never created as root:root (which would break writes inside the non-root container).
    if os.geteuid() == 0 and st.st_uid != 0:
        # Ensure parent staging dirs are traverse-only (0711) so dropped-privilege uid can write into its 0700 dir
        dst_dir = os.path.dirname(dst_db)
        for parent in (os.path.dirname(dst_root), dst_root, os.path.dirname(dst_dir)):
            if os.path.isdir(parent):
                os.chmod(parent, 0o711)
        os.chmod(dst_dir, 0o700)
        os.chown(dst_dir, st.st_uid, st.st_gid)
        pid = os.fork()
        if pid == 0:
            try:
                os.setgroups([])
                os.setgid(st.st_gid)
                os.setuid(st.st_uid)
                _run_sqlite_backup_in_process(src_db, dst_db)
                os._exit(0)
            except Exception as exc:
                sys.stderr.write(f"Backup child failed for {src_db}: {exc}\n")
                os._exit(1)
        _, status = os.waitpid(pid, 0)
        if not os.WIFEXITED(status) or os.WEXITSTATUS(status) != 0:
            raise RuntimeError(f"SQLite backup child failed for {src_db} (status={status})")
        return

    _run_sqlite_backup_in_process(src_db, dst_db)


def copy_uploads_safely(uploads_src: str, uploads_dst: str) -> int:
    copied = 0
    for root, dirs, files in os.walk(uploads_src, followlinks=False):
        dirs[:] = [d for d in dirs if not os.path.islink(os.path.join(root, d))]
        rel = os.path.relpath(root, uploads_src)
        target_dir = uploads_dst if rel == "." else os.path.join(uploads_dst, rel)
        os.makedirs(target_dir, exist_ok=True)
        for fname in files:
            src_f = os.path.join(root, fname)
            if os.path.islink(src_f) or not os.path.isfile(src_f):
                continue
            shutil.copy2(src_f, os.path.join(target_dir, fname))
            copied += 1
    return copied


if os.path.isdir(users_src) and not os.path.islink(users_src):
    for uid in sorted(os.listdir(users_src)):
        user_src_dir = os.path.join(users_src, uid)
        if not os.path.isdir(user_src_dir) or os.path.islink(user_src_dir):
            continue
        user_dst_dir = os.path.join(dst_root, "users", uid)
        os.makedirs(user_dst_dir, exist_ok=True)

        db_file = os.path.join(user_src_dir, "vocab.db")
        if os.path.isfile(db_file) and not os.path.islink(db_file):
            safe_sqlite_backup(db_file, os.path.join(user_dst_dir, "vocab.db"))
            backed_up_dbs += 1

        uploads_src = os.path.join(user_src_dir, "uploads")
        if os.path.isdir(uploads_src) and not os.path.islink(uploads_src):
            uploads_dst = os.path.join(user_dst_dir, "uploads")
            copied_upload_files += copy_uploads_safely(uploads_src, uploads_dst)

# Sao lưu thêm legacy root vocab.db nếu còn tồn tại
legacy_db = os.path.join(src_root, "vocab.db")
if os.path.isfile(legacy_db) and not os.path.islink(legacy_db):
    safe_sqlite_backup(legacy_db, os.path.join(dst_root, "vocab.db"))
    backed_up_dbs += 1

print(f"Snapshot OK: {backed_up_dbs} SQLite DB(s) verified, {copied_upload_files} upload file(s) copied.")
PYEOF

ARCHIVE_PATH="${WORK_DIR}/${ARCHIVE_NAME}"
tar -C "${STAGE_DIR}" -czf "${ARCHIVE_PATH}" .
ARCHIVE_SIZE="$(du -h "${ARCHIVE_PATH}" | awk '{print $1}')"
log "Đã nén bản sao lưu: ${ARCHIVE_NAME} (${ARCHIVE_SIZE})"

if [[ "${DRY_RUN}" == "1" ]]; then
  if [[ -n "${BACKUP_LOCAL_OUT_DIR:-}" ]]; then
    mkdir -p "${BACKUP_LOCAL_OUT_DIR}"
    cp "${ARCHIVE_PATH}" "${BACKUP_LOCAL_OUT_DIR}/${ARCHIVE_NAME}"
    log "DRY_RUN=1: Đã lưu cục bộ tại '${BACKUP_LOCAL_OUT_DIR}/${ARCHIVE_NAME}'."
  else
    log "DRY_RUN=1: Hoàn tất kiểm tra cục bộ (không tải lên GCS)."
  fi
  exit 0
fi

GCS_PREFIX="gs://${GCS_BACKUP_BUCKET}/vocabmaster"
GCS_TARGET="${GCS_PREFIX}/${ARCHIVE_NAME}"

if command -v gcloud >/dev/null 2>&1; then
  log "Đang tải lên ${GCS_TARGET} qua gcloud storage..."
  gcloud storage cp "${ARCHIVE_PATH}" "${GCS_TARGET}" --quiet

  # Xoay vòng bản sao lưu cũ hơn BACKUP_RETENTION_DAYS ngày
  CUTOFF_DATE="$(date -u -d "${BACKUP_RETENTION_DAYS} days ago" +'%Y%m%d')"
  log "Kiểm tra dọn bản sao lưu cũ hơn ${BACKUP_RETENTION_DAYS} ngày (trước ${CUTOFF_DATE})..."
  while IFS= read -r obj; do
    [[ -z "${obj}" ]] && continue
    fname="$(basename "${obj}")"
    if [[ "${fname}" =~ ^vocabmaster-backup-([0-9]{8})- ]]; then
      file_date="${BASH_REMATCH[1]}"
      if [[ "${file_date}" < "${CUTOFF_DATE}" ]]; then
        log "Xóa bản sao lưu cũ: ${obj}"
        gcloud storage rm "${obj}" --quiet || err "Không thể xóa ${obj}"
      fi
    fi
  done < <(gcloud storage ls "${GCS_PREFIX}/vocabmaster-backup-*.tar.gz" 2>/dev/null || true)
elif command -v gsutil >/dev/null 2>&1; then
  log "Đang tải lên ${GCS_TARGET} qua gsutil..."
  gsutil -q cp "${ARCHIVE_PATH}" "${GCS_TARGET}"

  CUTOFF_DATE="$(date -u -d "${BACKUP_RETENTION_DAYS} days ago" +'%Y%m%d')"
  while IFS= read -r obj; do
    [[ -z "${obj}" ]] && continue
    fname="$(basename "${obj}")"
    if [[ "${fname}" =~ ^vocabmaster-backup-([0-9]{8})- ]]; then
      file_date="${BASH_REMATCH[1]}"
      if [[ "${file_date}" < "${CUTOFF_DATE}" ]]; then
        log "Xóa bản sao lưu cũ: ${obj}"
        gsutil -q rm "${obj}" || err "Không thể xóa ${obj}"
      fi
    fi
  done < <(gsutil ls "${GCS_PREFIX}/vocabmaster-backup-*.tar.gz" 2>/dev/null || true)
else
  err "Không tìm thấy lệnh 'gcloud' hoặc 'gsutil'. Vui lòng cài Google Cloud CLI."
  exit 1
fi

log "Sao lưu thành công lên ${GCS_TARGET}."
