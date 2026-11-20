FROM python:3.12-slim

WORKDIR /app

ENV PYTHONUNBUFFERED=1 \
    VOCAB_DATA_DIR=/app/data

# Cài đặt thư viện phụ thuộc
COPY requirements.txt .
RUN pip install --no-cache-dir -r requirements.txt

# Tạo thư mục dữ liệu bền vững cho SQLite (vocab.db) và ảnh nền (uploads)
RUN mkdir -p /app/data/uploads

# Sao chép mã nguồn ứng dụng (bao gồm app/dict_av.db) và script seed
COPY app/ ./app/
COPY seed_data.py .

# Mở cổng 8000
EXPOSE 8000

# Kiểm tra sức khỏe container qua /api/health (không cần curl)
HEALTHCHECK --interval=30s --timeout=5s --start-period=15s --retries=3 \
  CMD python -c "import os, sys, urllib.request; port = os.environ.get('PORT') or '8000'; r = urllib.request.urlopen(f'http://127.0.0.1:{port}/api/health', timeout=3); sys.exit(0 if r.status == 200 else 1)"

# Khởi chạy ứng dụng (ưu tiên biến môi trường PORT của Render, mặc định 8000)
CMD ["sh", "-c", "python -m uvicorn app.main:app --host 0.0.0.0 --port ${PORT:-8000}"]
