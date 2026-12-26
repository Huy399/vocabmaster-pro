# Hướng dẫn Triển khai VocabMaster Pro trên Google Compute Engine (`e2-micro`)

Tài liệu này hướng dẫn từng bước triển khai **VocabMaster Pro (đa người dùng tách biệt hoàn toàn)** lên 1 VM **Google Compute Engine `e2-micro`** thuộc gói **Always Free Tier**, chạy **Docker Compose + Caddy tự động HTTPS** và sao lưu SQLite WAL hằng đêm lên **Google Cloud Storage (GCS)**.

---

## Mục lục
1. [Bước 1 — Thiết lập Firebase Authentication (Google Sign-In)](#bước-1--thiết-lập-firebase-authentication-google-sign-in)
2. [Bước 2 — Tạo VM GCE `e2-micro` (Always Free) & Tên miền](#bước-2--tạo-vm-gce-e2-micro-always-free--tên-miền)
3. [Bước 3 — Cài Docker Engine, Compose & Tạo 2 GB Swap](#bước-3--cài-docker-engine-compose--tạo-2-gb-swap)
4. [Bước 4 — Cấu hình `.env` & Khởi chạy Production](#bước-4--cấu-hình-env--khởi-chạy-production)
5. [Bước 5 — Thiết lập GCS Bucket, IAM tối thiểu & Cron Backup hằng đêm](#bước-5--thiết-lập-gcs-bucket-iam-tối-thiểu--cron-backup-hằng-đêm)
6. [Bước 6 — Quy trình Khôi phục dữ liệu (Restore Test)](#bước-6--quy-trình-khôi-phục-dữ-liệu-restore-test)
7. [Bước 7 — Cập nhật phiên bản, Giám sát & Rollback](#bước-7--cập-nhật-phiên-bản-giám-sát--rollback)
8. [Lưu ý bản quyền `pymupdf` (AGPL-3.0) & Cách chuyển sang `pypdf`](#lưu-ý-bản-quyền-pymupdf-agpl-30--cách-chuyển-sang-pypdf)

---

## Bước 1 — Thiết lập Firebase Authentication (Google Sign-In)

> **Lưu ý:** Backend chỉ dùng `google-auth` để xác thực JWT công khai của Google, nên bạn **KHÔNG cần tạo hay tải Service Account JSON** của Firebase.

1. Truy cập [Firebase Console](https://console.firebase.google.com/) → **Create a project** (có thể tắt Google Analytics).
2. Vào **Build → Authentication → Get started → Sign-in method**:
   - Chọn **Google** → bật **Enable** → chọn **Support email** → bấm **Save**.
3. Vào **Authentication → Settings → Authorized domains → Add domain**:
   - Thêm tên miền production của bạn (ví dụ `vocab.example.com` hoặc `myvocab.duckdns.org`).
   - Giữ sẵn `localhost` nếu muốn kiểm thử cục bộ.
4. Vào **Project settings (biểu tượng bánh răng) → General → Your apps → Add app → Web (`</>`)**:
   - Đặt tên app (vd: `VocabMaster Web`), không cần bật Firebase Hosting.
   - Ghi lại 6 giá trị công khai trong `firebaseConfig`:
     - `apiKey` → `FIREBASE_API_KEY`
     - `authDomain` → `FIREBASE_AUTH_DOMAIN`
     - `projectId` → `FIREBASE_PROJECT_ID`
     - `storageBucket` → `FIREBASE_STORAGE_BUCKET`
     - `messagingSenderId` → `FIREBASE_MESSAGING_SENDER_ID`
     - `appId` → `FIREBASE_APP_ID`

---

## Bước 2 — Tạo VM GCE `e2-micro` (Always Free) & Tên miền

### 2.1. Tạo VM `e2-micro` đúng chuẩn Always Free Tier
Để nằm trong hạn mức miễn phí dài hạn của Google Cloud:
- **Region (chỉ chọn 1 trong 3 vùng Mỹ):** `us-central1` (Iowa), `us-west1` (Oregon), hoặc `us-east1` (South Carolina).
- **Machine type:** `e2-micro` (2 vCPU chia sẻ, 1 GB RAM).
- **Boot disk:** Ubuntu **24.04 LTS** (hoặc 22.04 LTS), loại **Standard persistent disk** (KHÔNG chọn Balanced/SSD), dung lượng **30 GB**.
- **Firewall:** Tích chọn cả **Allow HTTP traffic** (port `80`) và **Allow HTTPS traffic** (port `443`).
- **Network tier:** Chọn **Standard** (tránh phát sinh cước egress không cần thiết).

Ví dụ tạo nhanh bằng `gcloud`:
```bash
gcloud compute instances create vocabmaster-vm \
  --zone=us-central1-a \
  --machine-type=e2-micro \
  --image-family=ubuntu-2404-lts-amd64 \
  --image-project=ubuntu-os-cloud \
  --boot-disk-size=30GB \
  --boot-disk-type=pd-standard \
  --tags=http-server,https-server
```

### 2.2. Trỏ tên miền về IP của VM (Tên miền riêng hoặc DuckDNS)
Lấy IP công khai (External IP) của VM trong Google Cloud Console (**Compute Engine → VM instances**):
- **Cách A — Tên miền riêng (Cloudflare / Namecheap / ...):**
  - Tạo bản ghi `A` cho `vocab.example.com` trỏ tới `<EXTERNAL_IP>` (nếu dùng Cloudflare, tắt đám mây cam **DNS only** lúc đầu để Caddy xin chứng chỉ Let's Encrypt trực tiếp).
- **Cách B — Miễn phí bằng DuckDNS:**
  1. Đăng nhập [duckdns.org](https://www.duckdns.org/), tạo subdomain (vd: `myvocab.duckdns.org`) và dán `<EXTERNAL_IP>`.
  2. (Tùy chọn) Nếu dùng IP động (ephemeral), thiết lập cron cập nhật IP DuckDNS mỗi 5 phút trên VM:
     ```bash
     (crontab -l 2>/dev/null; echo '*/5 * * * * curl -fsS "https://www.duckdns.org/update?domains=myvocab&token=YOUR_DUCKDNS_TOKEN&ip=" >/dev/null 2>&1') | crontab -
     ```
- Kiểm tra DNS đã phân giải đúng trước khi bật Caddy:
  ```bash
  dig +short vocab.example.com
  ```

---

## Bước 3 — Cài Docker Engine, Compose & Tạo 2 GB Swap

SSH vào VM (`gcloud compute ssh vocabmaster-vm --zone=us-central1-a`), sau đó chạy lần lượt:

### 3.1. Tạo 2 GB Swap (BẮT BUỘC trên `e2-micro` 1 GB RAM để tránh OOM khi build `pymupdf`)
```bash
sudo fallocate -l 2G /swapfile
sudo chmod 600 /swapfile
sudo mkswap /swapfile
sudo swapon /swapfile
echo '/swapfile none swap sw 0 0' | sudo tee -a /etc/fstab
echo 'vm.swappiness=20' | sudo tee -a /etc/sysctl.conf
sudo sysctl -p
free -h
```

### 3.2. Cài Docker Engine & Docker Compose plugin chính thức
```bash
sudo apt-get update
sudo apt-get install -y ca-certificates curl gnupg git python3
sudo install -m 0755 -d /etc/apt/keyrings
curl -fsSL https://download.docker.com/linux/ubuntu/gpg | sudo gpg --dearmor -o /etc/apt/keyrings/docker.gpg
sudo chmod a+r /etc/apt/keyrings/docker.gpg

echo \
  "deb [arch=$(dpkg --print-architecture) signed-by=/etc/apt/keyrings/docker.gpg] https://download.docker.com/linux/ubuntu \
  $(. /etc/os-release && echo "$VERSION_CODENAME") stable" | \
  sudo tee /etc/apt/sources.list.d/docker.list > /dev/null

sudo apt-get update
sudo apt-get install -y docker-ce docker-ce-cli containerd.io docker-compose-plugin
sudo usermod -aG docker "$USER"
newgrp docker
docker --version && docker compose version
```

---

## Bước 4 — Cấu hình `.env` & Khởi chạy Production

```bash
git clone <URL_REPO_CUA_BAN> ~/VocabMaster_Pro
cd ~/VocabMaster_Pro

cp .env.example .env
chmod 600 .env
nano .env
```

Điền đầy đủ các giá trị thật trong `.env`:
- `DOMAIN=vocab.example.com` (hoặc `myvocab.duckdns.org`)
- `AUTH_ENABLED=1`
- `FIREBASE_PROJECT_ID`, `FIREBASE_API_KEY`, `FIREBASE_AUTH_DOMAIN`, `FIREBASE_APP_ID`, `FIREBASE_STORAGE_BUCKET`, `FIREBASE_MESSAGING_SENDER_ID`
- `ALLOWED_EMAILS=ban1@gmail.com,ban2@gmail.com`
- `GCS_BACKUP_BUCKET=your-vocabmaster-backup-bucket`

Khởi chạy container:
```bash
docker compose -f docker-compose.prod.yml up -d --build
```

Kiểm tra trạng thái & chứng chỉ HTTPS:
```bash
docker compose -f docker-compose.prod.yml ps
docker compose -f docker-compose.prod.yml logs --tail=50 caddy
curl -fsS "https://${DOMAIN:-vocab.example.com}/api/health"
```
> **Bảo mật cổng:** Cổng `8000` của `vocabmaster` chỉ mở nội bộ trong Docker network `vocab_net`; Internet chỉ đi qua Caddy ở cổng `80`/`443` với HTTPS tự động.

---

## Bước 5 — Thiết lập GCS Bucket, IAM tối thiểu & Cron Backup hằng đêm

### 5.1. Tạo GCS Bucket (vùng Mỹ, Standard, chặn truy cập công khai)
```bash
export PROJECT_ID="your-gcp-project-id"
export BACKUP_BUCKET="vocabmaster-backups-${PROJECT_ID}"

gcloud storage buckets create "gs://${BACKUP_BUCKET}" \
  --project="${PROJECT_ID}" \
  --location=US-CENTRAL1 \
  --uniform-bucket-level-access \
  --public-access-prevention
```

### 5.2. Cấp quyền IAM tối thiểu cho Service Account của VM
Chỉ cấp quyền đọc/ghi/xóa object trên đúng bucket backup (`roles/storage.objectAdmin` scoped trên bucket, KHÔNG cấp quyền cấp Project):
```bash
# Lấy email Service Account gắn với VM
VM_SA="$(gcloud compute instances describe vocabmaster-vm --zone=us-central1-a --format='get(serviceAccounts[0].email)')"

gcloud storage buckets add-iam-policy-binding "gs://${BACKUP_BUCKET}" \
  --member="serviceAccount:${VM_SA}" \
  --role="roles/storage.objectAdmin"
```
> **Lưu ý GCE Scope:** Nếu VM dùng default Compute Engine Service Account, đảm bảo VM có OAuth scope `storage-rw` (hoặc `cloud-platform`) — hoặc tạo 1 dedicated Service Account chỉ có quyền bucket trên rồi gắn cho VM.

### 5.3. Kiểm thử chạy tay & Cài Cron chạy hằng đêm (03:15 UTC)
```bash
cd ~/VocabMaster_Pro
chmod +x scripts/backup_gcs.sh

# Chạy thử 1 lần để kiểm tra (cần sudo vì Docker volume mountpoint thuộc root)
sudo -E bash scripts/backup_gcs.sh

# Thêm cron chạy lúc 03:15 UTC hằng ngày, ghi log xoay vòng
sudo crontab -l 2>/dev/null | grep -v 'backup_gcs.sh' > /tmp/root_cron || true
echo "15 3 * * * /home/${USER}/VocabMaster_Pro/scripts/backup_gcs.sh >> /var/log/vocabmaster-backup.log 2>&1" >> /tmp/root_cron
sudo crontab /tmp/root_cron && rm -f /tmp/root_cron
```

---

## Bước 6 — Quy trình Khôi phục dữ liệu (Restore Test)

Nên kiểm tra khôi phục ít nhất 1 lần sau khi cài đặt để đảm bảo bản sao lưu hoạt động tốt:

```bash
# 1. Xem danh sách bản sao lưu mới nhất trên GCS
gcloud storage ls "gs://${BACKUP_BUCKET}/vocabmaster/"

# 2. Tải bản mới nhất về thư mục tạm và kiểm tra integrity trước khi ghi đè
mkdir -p /tmp/restore-test
gcloud storage cp "gs://${BACKUP_BUCKET}/vocabmaster/vocabmaster-backup-YYYYMMDD-HHMMSSZ.tar.gz" /tmp/restore-test/backup.tar.gz
tar -xzf /tmp/restore-test/backup.tar.gz -C /tmp/restore-test

python3 - <<'PY'
import glob, sqlite3
for db in glob.glob('/tmp/restore-test/users/*/vocab.db'):
    c = sqlite3.connect(db)
    print(db, c.execute('PRAGMA integrity_check;').fetchone())
    c.close()
PY

# 3. Khi cần khôi phục thật lên production:
cd ~/VocabMaster_Pro
docker compose -f docker-compose.prod.yml stop vocabmaster
VOL_MP="$(sudo docker volume inspect -f '{{ .Mountpoint }}' "$(sudo docker volume ls --format '{{.Name}}' | grep -E '(^|_)vocab_data$' | head -n 1)")"
sudo rm -rf "${VOL_MP}/users"
sudo tar -xzf /tmp/restore-test/backup.tar.gz -C "${VOL_MP}"
sudo chown -R 10001:10001 "${VOL_MP}"
docker compose -f docker-compose.prod.yml start vocabmaster
rm -rf /tmp/restore-test
```

---

## Bước 7 — Cập nhật phiên bản, Giám sát & Rollback

### Cập nhật bản mới
```bash
cd ~/VocabMaster_Pro
# Sao lưu trước khi cập nhật
sudo -E bash scripts/backup_gcs.sh
# Kéo code mới & rebuild
git pull --ff-only
docker compose -f docker-compose.prod.yml up -d --build
```

### Giám sát RAM, Đĩa & Logs
```bash
free -h
df -h /
docker stats --no-stream
docker compose -f docker-compose.prod.yml logs --tail=100 vocabmaster
tail -n 50 /var/log/vocabmaster-backup.log
```

### Rollback nhanh khi lỗi
```bash
cd ~/VocabMaster_Pro
git log -n 5 --oneline
git checkout <COMMIT_ON_DINH_TRUOC_DO>
docker compose -f docker-compose.prod.yml up -d --build
```

---

## Lưu ý bản quyền `pymupdf` (AGPL-3.0) & Cách chuyển sang `pypdf`

- `pymupdf` (PyMuPDF / MuPDF) được phát hành theo giấy phép **GNU AGPL-3.0**. Nếu bạn vận hành ứng dụng cho nhóm nhỏ nội bộ nhưng muốn tránh hoàn toàn nghĩa vụ AGPL-3.0 (hoặc muốn giảm thêm ~40 MB dung lượng image & RAM khi build trên `e2-micro`), `app/parsers.py` đã có sẵn nhánh fallback sang `pypdf` (giấy phép BSD-3-Clause).
- **Cách gỡ `pymupdf` để dùng thuần `pypdf`:**
  1. Xóa dòng `pymupdf==...` trong `requirements.txt`.
  2. Build lại image: `docker compose -f docker-compose.prod.yml up -d --build`.
  3. Kiểm tra tải lên 1 file `.pdf` mẫu: `extract_text_from_pdf()` sẽ tự động dùng `pypdf` mà không cần sửa code.
