"""
File parsers for PDF, DOCX, TXT and CSV documents with text extraction and context matching.
"""
import io
import re
import csv
import zipfile
import unicodedata
import logging
from typing import List, Optional, Tuple
import pypdf
import docx

logger = logging.getLogger(__name__)

__all__ = [
    "normalize_unicode",
    "unhyphenate_text",
    "extract_text_from_pdf",
    "extract_docx_text_and_tables",
    "extract_text_from_docx",
    "extract_text_from_txt",
    "extract_text_from_csv",
    "clean_text",
    "split_into_sentences",
    "find_context_sentence",
    "build_word_context_map",
]

try:
    import pymupdf
    HAS_PYMUPDF = True
except ImportError:
    HAS_PYMUPDF = False

# Biểu thức chính quy phát hiện tiếng Việt bao gồm cả Unicode NFC dựng sẵn và NFD tổ hợp
VN_ACCENT_PATTERN = re.compile(
    r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ'
    r'\u0300\u0301\u0303\u0309\u0323\u02c6\u0306\u031b]',
    re.IGNORECASE
)

# Bảng chuyển đổi chuẩn hóa ligatures typographic (chữ ghép in ấn) sang ký tự chuẩn
LIGATURE_TRANS = str.maketrans({
    'ﬁ': 'fi',
    'ﬂ': 'fl',
    'ﬀ': 'ff',
    'ﬃ': 'ffi',
    'ﬄ': 'ffl',
    'ﬅ': 'ft',
    'ﬆ': 'st',
})

# Tiền tố từ ghép tiếng Anh phổ biến cần bảo toàn dấu gạch nối khi ngắt dòng
COMPOUND_PREFIXES = {
    "well", "self", "non", "pre", "re", "co", "anti", "multi", "inter",
    "sub", "super", "over", "under", "cross", "full", "high", "low",
    "long", "short", "part", "cutting", "state", "user", "open", "real",
    "single", "double", "e"
}

# Các từ đơn tiếng Anh phổ biến bắt đầu bằng tiền tố re/pro/pre/sub nhưng không phải từ ghép
SINGLE_WORDS_PREFIX = {
    "resilient", "processing", "recommend", "recognize", "recover", "require",
    "request", "remain", "remember", "repeat", "report", "represent",
    "research", "respect", "respond", "result", "return", "reveal", "review",
    "present", "prevent", "prepare", "predict", "prefer", "precise",
    "continue", "connect", "control", "consider", "contain", "contact",
    "subject", "submit", "substance", "substantial", "substitute", "efficient",
    "flexible", "architecture", "example", "information"
}

HEADER_KEYWORDS = {
    "word", "vocabulary", "term", "title", "text", "meaning", "ipa", "pos",
    "level", "example", "id", "stt", "definition", "vietnamese", "english",
    "part of speech", "translation", "cefr"
}

METADATA_HEADER_COLUMNS = {"title", "id", "stt", "label", "tag", "category", "type", "topic", "pos"}
CONTENT_HEADER_COLUMNS = {"text", "content", "sentence", "story", "paragraph", "example", "meaning", "definition", "word", "vocabulary", "term"}

MAX_PDF_PAGES = 300
MAX_DOCX_UNCOMPRESSED_SIZE = 50 * 1024 * 1024  # 50MB
_DOCX_ZIP_CHUNK_SIZE = 64 * 1024

# Linear non-backtracking heading pattern (e.g. "26 BIOME (n)", "12 LONG-TERM GOAL (n.p)")
_NUMBERED_HEADING_PAT = r"[ \t]*\d+[ \t]+[A-Z][A-Z-]*(?:[ \t]+[A-Z-]+){0,6}[ \t]*\([a-z,. ]{1,20}\)"
_NUMBERED_HEADING_SPLIT_RE = re.compile(rf"\n(?={_NUMBERED_HEADING_PAT})")
_NUMBERED_HEADING_START_RE = re.compile(rf"^{_NUMBERED_HEADING_PAT}")

# Strip /.../ ONLY when standalone and containing at least one true IPA phonetic symbol
_IPA_SYMBOLS = r"əɪɒʌʊæɛθðʃʒŋˈˌːˑɔɑɜɚɹɾɫɬɮβçɧħʔʕɦɥʋɰɻʁʀɢɴɱɲɳʈɖɟɡᵻᵿʤʧ"
_IPA_CHARS = rf"a-z{_IPA_SYMBOLS}.\-~"
_IPA_SEGMENT_RE = re.compile(
    rf"(?<![A-Za-z0-9])/(?=[{_IPA_CHARS}\s]{{1,60}}/)(?=[^/\n]*[{_IPA_SYMBOLS}])[{_IPA_CHARS}\s]{{1,60}}/(?![A-Za-z0-9])",
    re.IGNORECASE,
)


def _header_matches(cell: str, keywords: set) -> bool:
    """Match a CSV header cell by exact normalized label or normalized word token (no raw substring)."""
    raw = (cell or "").strip()
    if not raw or raw.endswith((".", "!", "?")):
        return False
    norm = re.sub(r"[^a-z0-9]+", " ", raw.lower()).strip()
    if not norm:
        return False
    if norm in keywords:
        return True
    tokens = norm.split()
    if len(tokens) > 4:
        return False
    return any(tok in keywords for tok in tokens)

def normalize_unicode(text: str) -> str:
    """
    Chuẩn hóa toàn bộ chuỗi về Unicode NFC chuẩn quốc tế, xử lý ligatures và loại bỏ khoảng trắng vô hình:
    - Chuẩn hóa các ligatures in ấn (ﬁ -> fi, ﬂ -> fl, ﬀ -> ff, ﬃ -> ffi, ﬄ -> ffl, ﬅ -> ft, ﬆ -> st).
    - Loại bỏ Zero-width space (\u200b), BOM (\ufeff), Soft hyphen (\u00ad).
    - Chuẩn hóa Non-breaking space (\u00a0, \u202f, \u3000) về khoảng trắng đơn chuẩn.
    """
    if not text:
        return ""
    # 1. Chuyển đổi ligatures sang ký tự tiêu chuẩn
    text = text.translate(LIGATURE_TRANS)
    # 2. Chuẩn hóa chuẩn NFC
    normalized = unicodedata.normalize("NFC", text)
    # 3. Loại bỏ ký tự vô hình / rác
    normalized = re.sub(r'[\u200b\u200c\u200d\u200e\u200f\ufeff\u00ad]', '', normalized)
    normalized = normalized.replace('\u00a0', ' ').replace('\u202f', ' ').replace('\u3000', ' ')
    return normalized

def unhyphenate_text(text: str) -> str:
    """
    Sửa lỗi nối từ tiếng Anh bị ngắt dòng bởi dấu gạch nối trong PDF hoặc văn bản:
    - Nối các từ bị ngắt dòng thông thường: 'ex-\nample' -> 'example', 're-\nsilient' -> 'resilient'.
    - Bảo toàn dấu gạch nối nếu tiền tố là compound prefix đã biết ('well-\nknown' -> 'well-known', 'e-\nmail' -> 'e-mail')
      hoặc khi phần thứ hai viết hoa ('A-\nB' -> 'A-B').
    """
    if not text:
        return ""

    def _replace_hyphen(m):
        prefix = m.group(1)
        suffix = m.group(2)
        if suffix and suffix[0].isupper():
            return f"{prefix}-{suffix}"

        pref_l = prefix.lower()
        suff_l = suffix.lower()
        joined = f"{pref_l}{suff_l}"

        if joined in SINGLE_WORDS_PREFIX:
            return f"{prefix}{suffix}"

        if pref_l in COMPOUND_PREFIXES:
            return f"{prefix}-{suffix}"

        return f"{prefix}{suffix}"

    return re.sub(r'([A-Za-z]+)[-\u2010\u2011\u00ad]\s*[\r\n]+\s*([A-Za-z]+)', _replace_hyphen, text)

def extract_text_from_pdf(file_bytes: bytes) -> str:
    """Trích xuất văn bản từ nội dung nhị phân của file PDF bằng PyMuPDF hoặc pypdf fallback an toàn (tối đa 300 trang)."""
    if not file_bytes or len(file_bytes) < 8:
        return ""

    extracted_chunks = []
    if HAS_PYMUPDF:
        try:
            with pymupdf.open(stream=file_bytes, filetype="pdf") as doc:
                if doc.is_encrypted:
                    try:
                        doc.authenticate("")
                    except Exception as auth_err:
                        logger.debug(f"PyMuPDF authenticate failed: {auth_err}")
                for page_idx, page in enumerate(doc):
                    if page_idx >= MAX_PDF_PAGES:
                        logger.info(f"PyMuPDF: Reached max PDF page limit ({MAX_PDF_PAGES})")
                        break
                    table_rects = []
                    try:
                        tabs = page.find_tables()
                        if tabs and tabs.tables:
                            for tab in tabs.tables:
                                if getattr(tab, "bbox", None):
                                    table_rects.append(pymupdf.Rect(tab.bbox))
                                for row in tab.extract():
                                    clean_cells = [
                                        str(c).strip().replace('\n', ' ')
                                        for c in row
                                        if c is not None and str(c).strip() and str(c).strip().lower() != 'none'
                                    ]
                                    if clean_cells:
                                        extracted_chunks.append(" | ".join(clean_cells))
                    except Exception as tab_err:
                        logger.debug(f"PyMuPDF page table extraction failed: {tab_err}")
                    try:
                        if table_rects:
                            non_table_lines = []
                            page_dict = page.get_text("dict")
                            for block in page_dict.get("blocks", []):
                                if block.get("type") != 0:
                                    continue
                                for line in block.get("lines", []):
                                    lx0, ly0, lx1, ly1 = line.get("bbox", (0, 0, 0, 0))
                                    cx, cy = (lx0 + lx1) * 0.5, (ly0 + ly1) * 0.5
                                    if any(
                                        (r.x0 - 2.0) <= cx <= (r.x1 + 2.0) and (r.y0 - 2.0) <= cy <= (r.y1 + 2.0)
                                        for r in table_rects
                                    ):
                                        continue
                                    line_txt = "".join(s.get("text", "") for s in line.get("spans", [])).strip()
                                    if line_txt:
                                        non_table_lines.append(line_txt)
                            t = "\n".join(non_table_lines)
                        else:
                            t = page.get_text("text")
                        if t and t.strip():
                            extracted_chunks.append(t.strip())
                    except Exception as text_err:
                        logger.debug(f"PyMuPDF page text extraction failed: {text_err}")
            if extracted_chunks:
                full_text = "\n\n".join(extracted_chunks)
                full_text = unhyphenate_text(full_text)
                return normalize_unicode(full_text)
        except Exception as e:
            logger.warning(f"PyMuPDF read error: {e}, falling back to pypdf")

    # Fallback an toàn sang pypdf
    try:
        reader = pypdf.PdfReader(io.BytesIO(file_bytes))
        if reader.is_encrypted:
            try:
                reader.decrypt("")
            except Exception as dec_err:
                logger.debug(f"pypdf decrypt failed: {dec_err}")
        for page_idx, page in enumerate(reader.pages):
            if page_idx >= MAX_PDF_PAGES:
                logger.info(f"pypdf: Reached max PDF page limit ({MAX_PDF_PAGES})")
                break
            try:
                page_text = page.extract_text()
                if page_text and page_text.strip():
                    extracted_chunks.append(page_text.strip())
            except Exception as e:
                logger.error(f"Error reading PDF page {page_idx}: {e}")
    except Exception as e:
        logger.error(f"pypdf error: {e}", exc_info=True)

    full_text = "\n\n".join(extracted_chunks)
    full_text = unhyphenate_text(full_text)
    return normalize_unicode(full_text)

def _check_docx_zip_safe(file_bytes: bytes) -> bool:
    """Verify DOCX zip archive by streaming actual decompressed bytes against MAX_DOCX_UNCOMPRESSED_SIZE."""
    try:
        with zipfile.ZipFile(io.BytesIO(file_bytes)) as zf:
            infos = zf.infolist()
            header_total = sum(info.file_size for info in infos)
            if header_total > MAX_DOCX_UNCOMPRESSED_SIZE:
                logger.warning(f"DOCX header uncompressed size {header_total} exceeds limit {MAX_DOCX_UNCOMPRESSED_SIZE}")
                return False
            actual_total = 0
            for info in infos:
                with zf.open(info, "r") as member:
                    while True:
                        chunk = member.read(_DOCX_ZIP_CHUNK_SIZE)
                        if not chunk:
                            break
                        actual_total += len(chunk)
                        if actual_total > MAX_DOCX_UNCOMPRESSED_SIZE:
                            logger.warning(
                                f"DOCX actual decompressed size {actual_total} exceeds limit {MAX_DOCX_UNCOMPRESSED_SIZE}"
                            )
                            return False
        return True
    except Exception as zip_err:
        logger.error(f"Failed to inspect DOCX zip: {zip_err}", exc_info=True)
        return False


def extract_docx_text_and_tables(file_bytes: bytes) -> Tuple[str, List[List[List[str]]]]:
    """Trích xuất đồng thời văn bản và các bảng từ DOCX trong một lần mở Document duy nhất."""
    if not file_bytes or len(file_bytes) < 8:
        return "", []
    if not _check_docx_zip_safe(file_bytes):
        return "", []

    try:
        doc = docx.Document(io.BytesIO(file_bytes))
    except Exception as e:
        logger.error(f"Failed to open DOCX: {e}", exc_info=True)
        return "", []

    chunks = []
    tables_data: List[List[List[str]]] = []
    try:
        for element in doc.element.body:
            if element.tag.endswith('p'):
                text = "".join(node.text for node in element.iter() if node.tag.endswith('t') and node.text).strip()
                if text:
                    chunks.append(text)
            elif element.tag.endswith('tbl'):
                table = docx.table.Table(element, doc)
                t_rows: List[List[str]] = []
                for row in table.rows:
                    seen_cells = set()
                    row_cells = []
                    raw_cells = []
                    for cell in row.cells:
                        if cell._tc not in seen_cells:
                            seen_cells.add(cell._tc)
                            c_text = normalize_unicode(cell.text.strip().replace('\n', ' '))
                            raw_cells.append(c_text)
                            if c_text:
                                row_cells.append(c_text)
                    if row_cells:
                        chunks.append(" | ".join(row_cells))
                    if any(raw_cells):
                        t_rows.append(raw_cells)
                if t_rows:
                    tables_data.append(t_rows)
            elif element.tag.endswith('sdt'):
                for p in element.iter():
                    if p.tag.endswith('p'):
                        p_text = "".join(node.text for node in p.iter() if node.tag.endswith('t') and node.text).strip()
                        if p_text:
                            chunks.append(p_text)
    except Exception as e:
        logger.warning(f"DOCX body element traversal failed: {e}; falling back to paragraphs/tables")
        for p in doc.paragraphs:
            if p.text.strip():
                chunks.append(p.text.strip())
        for table in doc.tables:
            t_rows = []
            for row in table.rows:
                raw_cells = [normalize_unicode(c.text.strip().replace('\n', ' ')) for c in row.cells]
                r_text = " | ".join(c for c in raw_cells if c)
                if r_text:
                    chunks.append(r_text)
                if any(raw_cells):
                    t_rows.append(raw_cells)
            if t_rows:
                tables_data.append(t_rows)

    return normalize_unicode("\n\n".join(chunks)), tables_data


def extract_text_from_docx(file_bytes: bytes) -> str:
    """Trích xuất văn bản từ DOCX bảo toàn thứ tự xuất hiện giữa đoạn văn và bảng biểu (kiểm tra giới hạn 50MB chống zip bomb)."""
    text, _ = extract_docx_text_and_tables(file_bytes)
    return text

def extract_text_from_txt(file_bytes: bytes) -> str:
    """Tự động nhận diện bảng mã UTF-16 BOM, UTF-8-SIG, UTF-8, UTF-16, Windows-1258, CP1252, Latin-1."""
    if not file_bytes:
        return ""

    # 1. UTF-16 có BOM (LE hoặc BE)
    if file_bytes.startswith((b'\xff\xfe', b'\xfe\xff')):
        try:
            decoded = file_bytes.decode('utf-16')
            if '\x00' not in decoded:
                return normalize_unicode(decoded.strip())
        except UnicodeDecodeError:
            pass

    # 2. UTF-8 có BOM
    if file_bytes.startswith(b'\xef\xbb\xbf'):
        try:
            return normalize_unicode(file_bytes.decode('utf-8-sig').strip())
        except UnicodeDecodeError:
            pass

    # 3. UTF-8 chuẩn
    try:
        decoded = file_bytes.decode('utf-8')
        if '\x00' not in decoded:
            return normalize_unicode(decoded.strip())
    except UnicodeDecodeError:
        pass

    # 4. UTF-16 LE/BE không có BOM (phát hiện byte null xen kẽ chuẩn UTF-16 text)
    if b'\x00' in file_bytes[:1024]:
        for enc in ['utf-16-le', 'utf-16-be']:
            try:
                decoded = file_bytes.decode(enc)
                if '\x00' not in decoded and len(decoded) > 0:
                    printable_count = sum(1 for c in decoded if c.isprintable() or c in '\n\r\t')
                    if printable_count / len(decoded) > 0.85:
                        return normalize_unicode(decoded.strip())
            except UnicodeDecodeError:
                pass
        return ""

    # 5. Các bảng mã 8-bit phổ biến: Windows-1258 (tiếng Việt), cp1252, latin-1
    for enc in ["windows-1258", "cp1252", "latin-1"]:
        try:
            decoded = file_bytes.decode(enc)
            if '\x00' not in decoded:
                return normalize_unicode(decoded.strip())
        except UnicodeDecodeError:
            continue

    return ""

def extract_text_from_csv(content: bytes) -> str:
    """
    Trích xuất văn bản từ nội dung nhị phân của file CSV:
    - Tự động nhận diện bảng mã (utf-8-sig, utf-8, utf-16, windows-1258, cp1252, latin-1).
    - Chuẩn hóa ligatures và ký tự Unicode.
    - Phát hiện và bỏ qua hàng tiêu đề (header row chứa word, vocabulary, term, title, text, meaning, ipa, pos, level, example, id, stt).
    - Nếu CSV có cột tiêu đề/nhãn (như title,text), chỉ trích xuất từ cột nội dung hoặc nối bằng dấu chấm '. ' thay vì ' | '
      và bỏ qua nhãn metadata ngắn để tránh rò rỉ vào danh sách từ vựng và câu ví dụ.
    """
    if not content:
        return ""

    decoded_text = extract_text_from_txt(content)
    if not decoded_text:
        encodings = ["utf-8-sig", "utf-8", "utf-16", "windows-1258", "cp1252", "latin-1"]
        for enc in encodings:
            try:
                decoded_text = content.decode(enc)
                break
            except Exception:
                continue
    if not decoded_text:
        decoded_text = content.decode("utf-8", errors="ignore")

    decoded_text = normalize_unicode(decoded_text)
    if not decoded_text.strip():
        return ""

    lines_output = []
    try:
        sample = decoded_text[:4096]
        try:
            dialect = csv.Sniffer().sniff(sample, delimiters=[',', ';', '\t', '|'])
        except Exception:
            dialect = 'excel'
        reader = list(csv.reader(io.StringIO(decoded_text), dialect=dialect))
        if not reader:
            return ""

        # Phát hiện header row (giữ nguyên các ô rỗng để bảo toàn chỉ số cột)
        first_row_lower = [c.strip().lower() for c in reader[0]]
        has_header = any(
            _header_matches(cell, HEADER_KEYWORDS)
            for cell in first_row_lower
        )

        content_col_indices = None
        start_row_idx = 0

        if has_header:
            start_row_idx = 1
            content_cols = [
                i for i, h in enumerate(first_row_lower)
                if _header_matches(h, CONTENT_HEADER_COLUMNS) and not _header_matches(h, METADATA_HEADER_COLUMNS)
            ]
            if content_cols:
                content_col_indices = set(content_cols)

        for row in reader[start_row_idx:]:
            if not row:
                continue

            if content_col_indices is not None:
                cells_to_use = [
                    row[i].strip() for i in range(len(row))
                    if i in content_col_indices and row[i] and row[i].strip()
                ]
            else:
                cells_to_use = []
                for idx, c in enumerate(row):
                    c_clean = c.strip()
                    if not c_clean:
                        continue
                    if idx == 0 and len(c_clean.split()) <= 2 and not c_clean.endswith(('.', '!', '?')) and len(row) > 1:
                        if len(row[1].strip().split()) >= 4:
                            continue
                    cells_to_use.append(c_clean)

            if cells_to_use:
                line_str = ". ".join(cells_to_use)
                if not line_str.endswith(('.', '!', '?')):
                    line_str += "."
                lines_output.append(line_str)

    except Exception as e:
        logger.warning(f"csv.reader parse failed: {e}; falling back to line split")
        for line in decoded_text.splitlines():
            clean_line = line.strip()
            if clean_line:
                lines_output.append(clean_line)

    result = "\n".join(lines_output)
    return clean_text(result)

def clean_text(raw_text: str) -> str:
    """Làm sạch văn bản, nối từ bị ngắt dòng (unhyphenate), loại bỏ header/footer rác, website và chuẩn hóa khoảng trắng."""
    unhyphenated = unhyphenate_text(raw_text)
    normalized = normalize_unicode(unhyphenated)
    # Chỉ loại bỏ các liên kết quảng cáo thường gặp trong tài liệu luyện thi (giữ lại URL nội dung)
    cleaned = re.sub(r'https?://(?:www\.)?(?:tailieuonthi|facebook\.com|zalo\.me|citienglish)\S*', '', normalized, flags=re.IGNORECASE)
    cleaned = re.sub(r'TAILIEUONTHI\.NET', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Tài Liệu Ôn Thi Group', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'TRUNG TÂM NGOẠI NGỮ CITI ENGLISH', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'HOTLINE:\s*[\d\s]+', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Facebook:\s*\S+', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Compiled by\s+[^\n]+', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'Tiếng Anh Mr\.\s*Cường\s*\d*', '', cleaned, flags=re.IGNORECASE)
    cleaned = re.sub(r'TỪ VỰNG TIẾNG ANH SONG NGỮ BỔ SUNG', '', cleaned, flags=re.IGNORECASE)
    # Loại bỏ các đoạn script / style / iframe / svg độc hại khỏi văn bản bóc tách
    cleaned = re.sub(r'(?is)<\s*(?:script|style|svg|iframe|object|embed)[^>]*>.*?<\s*/\s*(?:script|style|svg|iframe|object|embed)\s*>', '', cleaned)
    cleaned = re.sub(r'(?is)<\s*(?:script|style|svg|iframe|object|embed)[^>]*>', '', cleaned)

    cleaned = re.sub(r'[\r\t]+', ' ', cleaned)
    cleaned = re.sub(r'\n{3,}', '\n\n', cleaned)
    cleaned = re.sub(r'[ ]{2,}', ' ', cleaned)
    return cleaned.strip()

def split_into_sentences(text: str) -> List[str]:
    """
    Tách văn bản thành danh sách các câu tiếng Anh hoàn chỉnh, mạch lạc và sạch sẽ:
    - Loại bỏ phiên âm IPA, nhãn Synonym, Antonym, nhãn từ loại
    - Bóc tách câu ví dụ chuẩn từ các khối mục từ vựng (bilingual vocabulary book)
    - Loại bỏ tiếng Việt chú thích và các ký tự rác
    """
    raw_clean = clean_text(text)
    clean_sentences = set()

    # 0. Bảo vệ tuyệt đối URLs khỏi các biểu thức regex phiên âm và ký hiệu
    url_map = {}
    def mask_url(match):
        token = f"URLPROTECTEDTOKEN{len(url_map)}"
        url_map[token] = match.group(0)
        return token
    raw_clean = re.sub(r'https?://[^\s<>"]+|www\.[^\s<>"]+', mask_url, raw_clean)

    # 1. Bóc tách câu từ các khối từ vựng có đánh số (ví dụ: 26 BIOME (n) ...)
    blocks = _NUMBERED_HEADING_SPLIT_RE.split(raw_clean)
    for b in blocks:
        b_sub = _NUMBERED_HEADING_START_RE.sub('', b)
        b_sub = _IPA_SEGMENT_RE.sub('', b_sub)
        b_sub = re.sub(r'^\s*(Synonym|Antonym|Synonyms|Antonyms)\s*:[^\n]*', '', b_sub, flags=re.MULTILINE | re.IGNORECASE)

        lines = [l.strip() for l in b_sub.split('\n') if l.strip()]
        eng_lines = []
        for l in lines:
            vn_chars = len(VN_ACCENT_PATTERN.findall(l))
            if vn_chars == 0 and not l.startswith(('Synonym', 'Antonym')) and not re.match(r'^\d+$', l):
                eng_lines.append(l)
        joined = ' '.join(eng_lines)
        sents = re.findall(r'([A-Z][^\n]{20,}[.!?])', joined)
        for s in sents:
            s_strip = s.strip()
            if ':' not in s_strip and not re.search(r'\((n|v|adj|adv)\)', s_strip):
                clean_sentences.add(s_strip)

    # 2. Bóc tách câu từ văn bản thông thường
    text_for_body = _IPA_SEGMENT_RE.sub('', raw_clean)
    text_for_body = re.sub(r'^\s*(Synonym|Antonym|Synonyms|Antonyms)\s*:[^\n]*', '', text_for_body, flags=re.MULTILINE | re.IGNORECASE)
    text_for_body = re.sub(r'\([^\)]*[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ][^\)]*\)', '', text_for_body)

    paragraphs = text_for_body.split('\n\n')
    for p in paragraphs:
        p_clean = re.sub(r'\s*\n\s*', ' ', p).strip()
        raw_sents = re.split(r'(?<=[.?!])\s+', p_clean)
        for s in raw_sents:
            s_clean = re.sub(r'\s+', ' ', s).strip()
            s_clean = re.sub(r'^[)\],.:;\s]+', '', s_clean).strip()
            if re.match(r'^[A-Z]', s_clean) and s_clean.endswith(('.', '!', '?')) and 20 <= len(s_clean) <= 250:
                vn_count = len(VN_ACCENT_PATTERN.findall(s_clean))
                if vn_count <= 1 and ':' not in s_clean and not re.search(r'\b(Synonym|Antonym)\b', s_clean, re.IGNORECASE) and not re.search(r'\((n|v|adj|adv)\)', s_clean):
                    clean_sentences.add(s_clean)

    def sentence_quality_score(s: str) -> int:
        length = len(s)
        if 50 <= length <= 130:
            return 1000 - abs(length - 80)
        elif 30 <= length < 50:
            return 500 + length
        else:
            return 200 - length

    # Khôi phục nguyên vẹn các URLs
    restored_sentences = []
    for s in clean_sentences:
        for token, orig_url in url_map.items():
            s = s.replace(token, orig_url)
        restored_sentences.append(s)

    return sorted(restored_sentences, key=sentence_quality_score, reverse=True)

def find_context_sentence(word: str, sentences: List[str]) -> Optional[str]:
    """Tìm câu trong tài liệu có chứa từ vựng tương ứng để làm ngữ cảnh thực tế."""
    w = (word or "").strip()
    if not w:
        return None
    pattern = re.compile(rf'\b{re.escape(w)}\b', re.IGNORECASE)
    for s in sentences:
        if pattern.search(s):
            return s
    return None

def build_word_context_map(sentences: List[str]) -> dict:
    """Tạo bản đồ từ -> câu ngữ cảnh O(1). Ưu tiên các câu ngắn gọn, mạch lạc."""
    word_to_sentence = {}
    for s in sentences:
        words = re.findall(r'\b[a-zA-Z]{3,}\b', s.lower())
        # Hỗ trợ cả các từ ghép nối bằng dấu gạch ngang (compound words)
        compounds = re.findall(r'\b[a-zA-Z]{2,}(?:-[a-zA-Z]{2,})+\b', s.lower())
        for w in words + compounds:
            if w not in word_to_sentence:
                word_to_sentence[w] = s
    return word_to_sentence
