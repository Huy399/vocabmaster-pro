FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    VOCAB_DATA_DIR=/app/data

# Cài đặt thư viện phụ thuộc production
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Sao chép mã nguồn ứng dụng (bao gồm app/dict_av.db) và script seed
COPY app/ ./app/
COPY seed_data.py .

# Tạo user non-root, chuyển dict_av.db sang journal_mode=DELETE để mở ?mode=ro khi /app chỉ đọc,
# và chỉ cấp quyền ghi cho /app/data (mã nguồn /app chỉ đọc)
RUN useradd --create-home --uid 10001 appuser \
    && python -c "import sqlite3; c = sqlite3.connect('/app/app/dict_av.db'); assert c.execute('PRAGMA journal_mode=DELETE').fetchone()[0].lower() == 'delete'; c.close()" \
    && mkdir -p /app/data/uploads \
    && chmod -R a+rX /app \
    && chown -R appuser:appuser /app/data

USER appuser

# Mở cổng 8000
EXPOSE 8000

# Kiểm tra sức khỏe container qua /api/health (không cần curl)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT') or '8000'; r = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3); sys.exit(0 if r.status == 200 else 1)"

# Khởi chạy ứng dụng với exec để nhận SIGTERM trực tiếp và tin cậy proxy headers trên Render
CMD ["sh", "-c", "exec python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers --forwarded-allow-ips='*'"]
