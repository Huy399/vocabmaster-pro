#!/usr/bin/env bash
# =================================================================
# VocabMaster Pro - One-Click Local Application Launcher
# =================================================================

set -euo pipefail

DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$DIR"

# Đảm bảo PATH có chứa thư mục bin cục bộ
export PATH="$HOME/.local/bin:$PATH"
export PYTHONPATH="$DIR${PYTHONPATH:+:$PYTHONPATH}"

# Tự động nạp .env nếu tồn tại (dùng khi test chế độ Firebase Auth cục bộ)
if [[ -f "$DIR/.env" ]]; then
    set -a
    # shellcheck disable=SC1091
    source "$DIR/.env"
    set +a
fi

PORT="${PORT:-8000}"

# Nếu chưa cấu hình Firebase cục bộ, tự bật DEV_NO_AUTH=1 và chỉ lắng nghe 127.0.0.1 để an toàn
if [[ -z "${FIREBASE_PROJECT_ID:-}" && -z "${DEV_NO_AUTH:-}" ]]; then
    export DEV_NO_AUTH=1
    HOST="${HOST:-127.0.0.1}"
    AUTH_MODE_LABEL="Local Dev (DEV_NO_AUTH=1 — chỉ lắng nghe 127.0.0.1)"
else
    HOST="${HOST:-127.0.0.1}"
    AUTH_MODE_LABEL="Firebase Auth (${FIREBASE_PROJECT_ID:-chưa cấu hình})"
fi

# Tự động giải phóng cổng nếu đang bị chiếm dụng bởi tiến trình cũ
if command -v fuser >/dev/null 2>&1; then
    fuser -k "${PORT}/tcp" >/dev/null 2>&1 || true
fi

echo "========================================================"
echo "🚀 Khởi động VocabMaster Pro Web Application..."
echo "📍 Thư mục: $DIR"
echo "🔐 Chế độ xác thực: $AUTH_MODE_LABEL"
echo "🌐 Địa chỉ truy cập: http://127.0.0.1:${PORT}"
echo "========================================================"

# Khởi tạo DB ban đầu nếu cần
python3 -c "from app.database import init_db; init_db()"

# Khởi chạy máy chủ FastAPI qua uvicorn
exec python3 -m uvicorn app.main:app --host "$HOST" --port "$PORT" --reload
