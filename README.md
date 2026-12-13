# VocabMaster Pro 🎓 - Web Học Từ Vựng Tiếng Anh Thông Minh

Hệ thống Web Application hoàn chỉnh giúp tự động hóa quá trình học từ vựng tiếng Anh từ tài liệu bạn tải lên (sách, bài báo, tài liệu học tập định dạng **PDF, DOCX, TXT, CSV**), kết hợp công cụ dịch ngữ cảnh, tra từ đồng/trái nghĩa và thuật toán lặp lại ngắt quãng hiện đại.

---

## 🌟 Các tính năng nổi bật

### 1. Cơ chế trích xuất từ vựng kép (Hybrid Extraction) & Nhập/Xuất dữ liệu
* **Chế độ Offline Smart NLP (Mặc định)**: Tự động quét và trích xuất từ vựng từ file PDF, DOCX, TXT với từ điển Anh–Việt tích hợp (`app/dict_av.db`, `app/offline_dict.json`), tìm câu ngữ cảnh thực tế, lọc stop words và gắn phiên âm IPA + cấp độ CEFR. Hoạt động 100% không cần API key.
* **Nhập CSV & Xuất Anki**: Hỗ trợ nhập danh sách từ vựng trực tiếp từ file `.csv` và xuất kho từ vựng ra file CSV tương thích Anki (kèm các cột `Synonyms`, `Antonyms`, `Exam` ở cuối).
* **Nhập bộ từ vựng đề thi (định dạng thẻ dọc & đa định dạng)**:
  * Tự động nhận diện 4 định dạng có cấu trúc qua lớp adapter tổng quát (`app/vocab_import/`):
    1. **Thẻ dọc đề thi (`exam_card`)**: file `.docx` / `.txt` có tiêu đề mã đề, phân mục phần đọc, dòng đầu dạng `1. word   /ipa/   (pos)`, kèm các dòng `Nghĩa tiếng Việt:`, `Vị trí: ... • Ngữ cảnh: ...`, `Đồng nghĩa (Synonyms):`, `Trái nghĩa (Antonyms):`.
    2. **Bảng Word (`table`)**: file `.docx` chứa bảng có hàng tiêu đề (ví dụ `Từ vựng | Loại từ | Phiên âm | Nghĩa | Đồng nghĩa | Trái nghĩa | Unit`).
    3. **CSV mở rộng (`csv`)**: file `.csv` có cột đồng nghĩa/trái nghĩa/bộ đề (`term/word`, `meaning`, `synonyms`, `antonyms`, `deck`, `section`). File CSV tối giản chỉ có `word,meaning` vẫn đi qua engine cũ để giữ nguyên hành vi.
    4. **Danh sách nội tuyến (`inline`)**: file `.txt` dạng `1. word (pos) /ipa/: nghĩa` kèm dòng `Syn:` / `Ant:` / `Example:` và tiêu đề `#`, `Unit`, `Lesson`, `Đề`.
  * **Báo cáo sau nhập & bảo toàn SRS**: hiển thị tóm tắt số từ, adapter nhận diện, số từ sẵn sàng cho chế độ Bẫy, số cụm từ và cảnh báo. Nhập lặp lại sẽ hợp nhất `exam_refs` và đồng/trái nghĩa mà không nhân bản từ hay reset tiến độ SM-2/FSRS.
  * **Thanh lọc Smart Deck dùng chung**: tự sinh động theo dữ liệu thực tế từ `GET /api/decks/tree` (lọc theo Bộ đề, Phần, `🧩 Cụm từ`, `🔥 Lặp nhiều bộ`), lưu trạng thái trong `localStorage["vm.examFilter"]` và áp dụng đồng bộ trên các tab học tập.
  * **Collocation Cloze (`Cụm từ 9+`) ở Tab 4**: đục lỗ thông minh theo loại cụm từ (`phr.v` đục tiểu từ cuối, `idiom` đục từ cuối không phải từ dừng, `n.p`/`adj.p`/`v.p` đục từ đầu không phải từ dừng), chấp nhận biến thể chính tả Anh–Anh / Anh–Mỹ (`ise/ize`, `yse/yze`, `our/or`).
  * **Trap Quiz (`CLOSEST / OPPOSITE / Trộn`) ở Tab 3**: trắc nghiệm đồng/trái nghĩa kiểu đề THPT Quốc gia có bẫy đảo chiều (đáp án trái chiều), câu thật trong đề (`📌`), phím tắt `A-D`/`1-4`, phạt SRS `quality=1` (`trap_type='reversal'`) khi dính bẫy và tổng kết cuối phiên.
  * **Bổ sung đồng/trái nghĩa tùy chọn (`POST /api/words/enrich-thesaurus`)**: tắt mặc định, chỉ kích hoạt khi bấm nút trong báo cáo nhập đối với các từ còn thiếu đồng/trái nghĩa.
* **Chế độ AI Đa Nhà Cung Cấp (Tùy chọn)**: Hỗ trợ **Google Gemini** (mặc định `gemini-3.8-flash`, cùng dòng `gemini-4-*`), **OpenAI**, **Groq**, **OpenRouter**, **DeepSeek** và **Custom / Local (Ollama, LM Studio)** trong mục **Cài đặt** trên giao diện web (chọn nhà cung cấp, chọn/nhập hoặc bấm **Làm mới** để tải danh sách model mới nhất trực tiếp từ API, nhập API Key hoặc Base URL, kiểm tra kết nối; khóa API chỉ lưu cục bộ trong `localStorage` của trình duyệt) để phân tích ngữ cảnh chuyên sâu và bóc tách từ vựng học thuật.

### 2. Chín (9) tab học tập & công cụ tích hợp
1. 📇 **1. Flashcards 3D**:
   * Hiệu ứng lật thẻ 3D mượt mà, phát âm chuẩn (US/UK) qua Web Speech API.
   * Hiển thị từ, loại từ, cấp độ CEFR, phiên âm IPA, nghĩa tiếng Việt và câu ví dụ ngữ cảnh.
   * Phím tắt: `Space` (Lật thẻ), `Mũi tên Trái/Phải` (Chuyển thẻ), `1/3/4/5` (Đánh giá độ nhớ).
2. 🧠 **2. Ôn tập SRS (FSRS v5 + SM-2)**:
   * Kết hợp thuật toán SuperMemo-2 (SM-2) và **FSRS v5** (theo dõi các chỉ số *Stability*, *Difficulty*, *Retrievability* và phát hiện *Leech*) để tính thời điểm ôn tập tối ưu dựa trên 4 mức đánh giá (`Quên`, `Khó`, `Tốt`, `Dễ`).
3. 🎯 **3. Trắc nghiệm (Quiz Mode)**:
   * Câu hỏi ngữ cảnh với 4 đáp án (1 đúng + 3 nhiễu), tính điểm và duy trì chuỗi thắng (Streak 🔥).
4. ✍️ **4. Điền từ vào câu (Fill in the Blanks)**:
   * Ẩn từ vựng trong chính câu ngữ cảnh từ tài liệu, có nút gợi ý chữ cái đầu và kiểm tra nhanh bằng phím `Enter`.
5. 🧩 **5. Ghép thẻ từ vựng (Word Matching Game)**:
   * Ghép đôi thẻ tiếng Anh với nghĩa tiếng Việt theo thời gian thực cùng hiệu ứng hoàn thành.
6. 🔀 **6. Đồng & Trái nghĩa (Thesaurus)**:
   * Tra cứu từ đồng nghĩa, trái nghĩa, phân tích sắc thái và dịch đa chiều.
7. 🌐 **7. Dịch thuật & Phân tích AI (Smart AI Translator)**:
   * Dịch câu/đoạn văn Anh–Việt thông minh kèm bóc tách từ vựng quan trọng để lưu thẳng vào kho học (hỗ trợ cả Offline & AI đa nhà cung cấp).
8. 📖 **8. Đọc tương tác (Interactive Document Reader)**:
   * Hiển thị nội dung tài liệu đã tải lên; click vào bất kỳ từ nào để tra nghĩa, nghe phát âm và bấm thêm vào danh sách học.
9. 📚 **9. Kho từ vựng & Quản lý (Manage & Anki)**:
   * Tìm kiếm, lọc theo trạng thái (`Mới`, `Đang học`, `Thành thạo`), thêm/sửa/xóa từ thủ công, quản lý tài liệu, tùy chỉnh ảnh nền và **xuất file CSV Anki**.

---

## 🚀 Hướng dẫn khởi chạy cục bộ

### Cách 1: Chạy bằng script 1 chạm
```bash
cd VocabMaster_Pro
./run.sh
```
*(Trên Windows có thể chạy `run.bat`)*

### Cách 2: Chạy trực tiếp qua Python
```bash
cd VocabMaster_Pro
pip install -r requirements.txt
python3 -m uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Sau khi khởi chạy, mở trình duyệt và truy cập:
👉 **`http://127.0.0.1:8000`** (hoặc `http://localhost:8000`)

---

## 🐳 Triển khai với Docker Compose

`docker-compose.yml` cấu hình sẵn named volume `vocab_data` gắn vào `/app/data` (tách biệt hoàn toàn khỏi mã nguồn `/app`, giúp rebuild image an toàn mà không mất dữ liệu SQLite hay ảnh nền tải lên):

```bash
cd VocabMaster_Pro
docker compose up -d --build
```

Kiểm tra trạng thái container và healthcheck:
```bash
docker compose ps
curl http://127.0.0.1:8000/api/health
```

---

## ☁️ Triển khai lên Render

Dự án đã có sẵn tệp [`render.yaml`](render.yaml) (Blueprint) sử dụng `runtime: docker` và `healthCheckPath: /api/health`.

1. Đẩy repository lên GitHub/GitLab và tạo **New Blueprint Instance** trên Render trỏ tới repo chứa `render.yaml`.
2. **Lưu ý quan trọng về SQLite persistence**:
   * Trên gói `free` của Render, hệ thống tệp là **tạm thời (ephemeral)** — mọi dữ liệu trong `vocab.db` và ảnh nền tải lên trong `/app/data/uploads` sẽ bị đặt lại khi service restart hoặc deploy phiên bản mới.
   * Để lưu trữ dữ liệu bền vững trên Render, hãy chuyển sang gói trả phí (từ `starter` trở lên) và bỏ comment khối `disk:` trong `render.yaml` (`mountPath: /app/data`, `sizeGB: 1`) khớp với `VOCAB_DATA_DIR=/app/data`.

---

## ⚙️ Biến môi trường (Environment Variables)

| Biến | Mặc định | Mô tả |
| --- | --- | --- |
| `VOCAB_DATA_DIR` | *(trống — lưu tại gốc dự án)* | Đường dẫn thư mục lưu trữ bền vững cho `vocab.db` và thư mục `uploads/` (ảnh nền tùy chỉnh). Trong Docker/Render đặt là `/app/data`. |
| `ADMIN_API_KEY` | *(trống — không khóa)* | Khóa bảo vệ tùy chọn cho các endpoint xóa hàng loạt (`DELETE /api/words`, `DELETE /api/documents`). Khi được thiết lập, client phải gửi header `X-Admin-Key` khớp giá trị này (nếu không sẽ nhận HTTP `403`). |
| `CORS_ORIGINS` | `http://localhost:8000,http://127.0.0.1:8000,http://localhost:3000` | Danh sách origin được phép gọi API CORS, phân tách bằng dấu phẩy. |
| `PORT` | `8000` | Cổng lắng nghe của Uvicorn (Render tự động truyền biến này). |
| `PYTHONUNBUFFERED` | `1` (trong Docker/Render) | Xuất log Python trực tiếp không qua bộ đệm. |

---

## 📁 Cấu trúc thư mục dự án

```text
VocabMaster_Pro/
├── app/
│   ├── main.py              # Máy chủ FastAPI và các REST API endpoints (/api/health, v.v.)
│   ├── database.py          # Quản lý SQLite database (hỗ trợ VOCAB_DATA_DIR)
│   ├── parsers.py           # Bộ đọc file PDF (pypdf/pymupdf), DOCX (python-docx), TXT, CSV
│   ├── vocab_engine.py      # Trích xuất từ vựng, dịch thuật & thesaurus (Gemini AI + Smart NLP)
│   ├── srs.py               # Thuật toán Spaced Repetition SM-2 kết hợp FSRS v5
│   ├── dict_av.db           # Từ điển Anh–Việt SQLite tích hợp (offline)
│   ├── offline_dict.json    # Dữ liệu từ điển bổ sung offline
│   ├── offline_full_dict.py # Bộ nạp từ điển offline mở rộng
│   └── static/              # Giao diện Single Page Application
│       ├── index.html       # Giao diện 9 tab HTML5 + TailwindCSS
│       ├── app.js           # Logic 9 chế độ học, Audio TTS, CSV/Anki, FSRS/SM-2
│       ├── style.css        # Hiệu ứng xoay thẻ 3D, Card animations & Themes
│       └── uploads/         # Thư mục ảnh nền mặc định khi chạy local
├── Dockerfile               # Docker image Python 3.12-slim kèm HEALTHCHECK /api/health
├── docker-compose.yml       # Triển khai Docker Compose với volume vocab_data:/app/data
├── render.yaml              # Render Blueprint (healthCheckPath, VOCAB_DATA_DIR, hướng dẫn disk)
├── seed_data.py             # Script nạp từ vựng mẫu ban đầu
├── requirements.txt         # Danh sách thư viện phụ thuộc
├── run.sh / run.bat         # Script khởi động máy chủ nhanh
├── test_*.py                # Bộ kiểm thử tự động (unit, E2E, lexical benchmark, security)
└── README.md                # Tài liệu hướng dẫn
```
