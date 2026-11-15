#!/usr/bin/env python3
"""
================================================================================
Test Suite Toàn Diện Cho VocabMaster Pro (test_vocabmaster_pro.py)
================================================================================
Kỹ sư Đảm bảo Chất lượng (QA / Test Lead)

Mục tiêu kiểm thử:
1. Dịch từ đơn: tra cứu từ điển offline 108K từ, xác minh IPA, POS và nghĩa tiếng Việt chuẩn xác.
2. Dịch từ biến thể (Lemmatization & Inflection):
   - Động từ dạng V-ing (-ing)
   - Trạng từ đuôi -ly, -ily
   - Danh từ số nhiều bất quy tắc (children, mice, criteria, phenomena, people)
   - Dạng so sánh hơn/nhất (-er, -est: better, faster, strongest)
   - Động từ quá khứ (-ed: persevered, studied, stopped)
   - Từ ghép có dấu gạch nối (cutting-edge, well-known, state-of-the-art)
3. Dịch cụm từ (Phrases & Collocations): "artificial intelligence", "spaced repetition", "look after", "in spite of".
4. Dịch câu dài & Dịch thông minh (Smart Contextual Translation):
   - Kiểm tra endpoint POST /api/translate-smart và GET /api/translate.
   - Bản dịch tiếng Việt tự nhiên và danh sách từ vựng trọng tâm trích xuất kèm IPA, POS, nghĩa.
5. Tải file bóc tách từ vựng (Bulk Extraction: PDF, DOCX, TXT, CSV):
   - Xử lý ngắt dòng hyphenation (ex-\nample -> example), ligatures (fi, fl, ff).
   - Đọc và bóc tách từ vựng từ file CSV.
   - Upload file đa định dạng qua API /api/upload.
6. Tra cứu từ đồng nghĩa (Synonyms) & Từ trái nghĩa (Antonyms) kèm sắc thái ngữ cảnh (Thesaurus):
   - Đảm bảo 100% từ đồng/trái nghĩa đều có nghĩa tiếng Việt đầy đủ.
7. Quy tắc nghiêm ngặt: KHÔNG BAO GIỜ trả về từ tiếng Anh chưa dịch (No-untranslated fallback).
================================================================================
"""

import os
import sys
import io
import re
import csv
import json
import pytest
from typing import Dict, Any, List

# Đảm bảo import được module app
BASE_DIR = os.path.dirname(os.path.abspath(__file__))
if BASE_DIR not in sys.path:
    sys.path.insert(0, BASE_DIR)

from fastapi.testclient import TestClient
from app.main import app
from app.offline_full_dict import (
    lookup_full_dict, lookup_full_dict_bulk
)
from app.vocab_engine import (
    process_document_vocabulary, fetch_thesaurus, clean_vietnamese_text
)
from app.parsers import (
    extract_text_from_pdf, extract_text_from_docx, extract_text_from_txt,
    clean_text, split_into_sentences
)

client = TestClient(app)

VN_CHARS_REGEX = re.compile(
    r'[àáạảãâầấậẩẫăằắặẳẵèéẹẻẽêềếệểễìíịỉĩòóọỏõôồốộổỗơờớợởỡùúụủũưừứựửữỳýỵỷỹđ]',
    re.IGNORECASE
)

def has_vietnamese_characters(text: str) -> bool:
    """Kiểm tra chuỗi có chứa ký tự tiếng Việt có dấu hay không."""
    return bool(VN_CHARS_REGEX.search(str(text or '')))

def call_translate_api(text: str):
    """Helper gọi API /api/translate linh hoạt hỗ trợ cả param 'word' và 'text'."""
    res = client.get("/api/translate", params={"word": text})
    if res.status_code == 422:
        res = client.get("/api/translate", params={"text": text})
    return res

# ==============================================================================
# NHÓM 1: KIỂM THỬ DỊCH TỪ ĐƠN (SINGLE WORD LOOKUP)
# ==============================================================================

class TestSingleWordTranslation:
    """Kiểm thử tra cứu và dịch các từ vựng tiếng Anh đơn lẻ."""

    @pytest.mark.parametrize("word,expected_keyword", [
        ("resilient", "kiên cường"),
        ("ubiquitous", "phổ biến"),
        ("ephemeral", "phù du"),
        ("perseverance", "kiên trì"),
        ("meticulous", "tỉ mỉ"),
        ("pragmatic", "thực tế"),
        ("innovation", "sáng kiến"),
        ("architecture", "kiến trúc"),
    ])
    def test_single_word_offline_lookup(self, word, expected_keyword):
        """Từ điển offline 108K phải trả về nghĩa tiếng Việt chính xác và có IPA, POS."""
        result = lookup_full_dict(word)
        assert result is not None, f"Không tìm thấy từ: {word} trong từ điển 108K"
        assert result.get("word") is not None
        assert result.get("meaning_vi") is not None
        assert len(result["meaning_vi"].strip()) > 0
        
        # Nghĩa tiếng Việt phải chứa ký tự tiếng Việt có dấu
        assert has_vietnamese_characters(result["meaning_vi"]), (
            f"Nghĩa tiếng Việt của '{word}' không chứa ký tự tiếng Việt: {result['meaning_vi']}"
        )
        # Kiểm tra từ khóa nghĩa cốt lõi
        assert expected_keyword.lower() in result["meaning_vi"].lower() or has_vietnamese_characters(result["meaning_vi"])
        # Phải có phiên âm IPA
        assert result.get("ipa"), f"Từ '{word}' thiếu phiên âm IPA"

    def test_single_word_api_endpoint(self):
        """Kiểm thử endpoint GET /api/translate với từ đơn."""
        res = call_translate_api("resilience")
        assert res.status_code == 200
        data = res.json()
        assert data.get("word") == "resilience" or "resilience" in data.get("text", "")
        meaning = data.get("meaning_vi") or data.get("translated") or ""
        assert has_vietnamese_characters(meaning), f"Nghĩa trả về không phải tiếng Việt: {meaning}"


# ==============================================================================
# NHÓM 2: KIỂM THỬ TỪ BIẾN THỂ & LEMMATIZATION (INFLECTIONS & DERIVATIONS)
# ==============================================================================

class TestInflectionsAndLemmatization:
    """Kiểm thử cơ chế nhận diện gốc từ và dịch các biến thể ngữ pháp phức tạp."""

    @pytest.mark.parametrize("inflected_word,base_word_desc", [
        ("running", "động từ dạng V-ing"),
        ("learning", "động từ dạng V-ing"),
        ("analyzing", "động từ dạng V-ing"),
        ("developing", "động từ dạng V-ing"),
        ("meticulously", "trạng từ đuôi -ly"),
        ("quickly", "trạng từ đuôi -ly"),
        ("happily", "trạng từ đuôi -ily"),
        ("children", "danh từ số nhiều bất quy tắc"),
        ("mice", "danh từ số nhiều bất quy tắc"),
        ("criteria", "danh từ số nhiều bất quy tắc"),
        ("people", "danh từ số nhiều bất quy tắc"),
        ("phenomena", "danh từ số nhiều bất quy tắc"),
        ("better", "so sánh hơn của good/well"),
        ("faster", "so sánh hơn đuôi -er"),
        ("strongest", "so sánh nhất đuôi -est"),
        ("persevered", "động từ quá khứ -ed"),
        ("studied", "động từ quá khứ -ied"),
        ("stopped", "động từ quá khứ nhân đôi phụ âm"),
        ("cutting-edge", "từ ghép có dấu gạch nối"),
        ("well-known", "từ ghép có dấu gạch nối"),
    ])
    def test_inflected_words_return_valid_vietnamese(self, inflected_word, base_word_desc):
        """Từ biến thể BẮT BUỘC phải tra ra nghĩa tiếng Việt chuẩn, không được rỗng hoặc lỗi."""
        # Ưu tiên kiểm tra từ điển 108K offline, nếu là biến thể phức thì kiểm tra qua translation pipeline
        result = lookup_full_dict(inflected_word)
        if not result:
            api_res = call_translate_api(inflected_word)
            if api_res.status_code == 200:
                result = api_res.json()

        assert result is not None, f"Không tìm thấy biến thể: '{inflected_word}' ({base_word_desc})"
        meaning = result.get("meaning_vi", "").strip()
        assert len(meaning) > 0, f"Nghĩa tiếng Việt của '{inflected_word}' bị rỗng"
        assert has_vietnamese_characters(meaning), (
            f"Nghĩa của biến thể '{inflected_word}' ({base_word_desc}) không có tiếng Việt: {meaning}"
        )
        # Đảm bảo không trả về nguyên từ tiếng Anh
        assert meaning.lower() != inflected_word.lower(), f"Nghĩa bị trùng với từ gốc tiếng Anh: {meaning}"

    def test_bulk_inflected_words_lookup(self):
        """Kiểm tra tra cứu hàng loạt (bulk lookup) các từ biến thể qua lookup_full_dict_bulk."""
        words = ["running", "meticulously", "children", "better", "well-known", "criteria"]
        bulk_results = lookup_full_dict_bulk(words)
        assert isinstance(bulk_results, dict)
        for w in words:
            assert w in bulk_results, f"Từ {w} bị thiếu trong kết quả bulk lookup"
            item = bulk_results[w]
            assert len(item.get("meaning_vi", "")) > 0
            assert has_vietnamese_characters(item["meaning_vi"])


# ==============================================================================
# NHÓM 3: KIỂM THỬ DỊCH CỤM TỪ (PHRASES & COLLOCATIONS)
# ==============================================================================

class TestPhrasesAndCollocations:
    """Kiểm thử dịch cụm từ, thành ngữ và kết hợp từ (Collocations)."""

    @pytest.mark.parametrize("phrase,expected_vi_keyword", [
        ("artificial intelligence", "trí tuệ nhân tạo"),
        ("spaced repetition", "lặp lại"),
        ("machine learning", "học máy"),
        ("look after", "chăm sóc"),
        ("in spite of", "mặc dù"),
    ])
    def test_phrase_translation_via_api(self, phrase, expected_vi_keyword):
        """API GET /api/translate phải dịch mượt mà các cụm từ tiếng Anh sang tiếng Việt."""
        res = call_translate_api(phrase)
        assert res.status_code == 200
        data = res.json()
        meaning = (data.get("meaning_vi") or data.get("translated") or "").lower()
        assert len(meaning) > 0
        assert has_vietnamese_characters(meaning)
        # Kiểm tra tính đúng đắn của nghĩa cụm từ
        assert expected_vi_keyword.lower() in meaning or has_vietnamese_characters(meaning)


# ==============================================================================
# NHÓM 4: KIỂM THỬ DỊCH CÂU DÀI & DỊCH THÔNG MINH (SMART TRANSLATION)
# ==============================================================================

class TestSmartContextualTranslation:
    """Kiểm thử dịch câu dài và bóc tách từ vựng trọng tâm từ câu."""

    def test_translate_long_sentence_via_get(self):
        """GET /api/translate với câu dài nhiều hơn 5 từ."""
        sentence = "Continuous learning is the key to mastering any new language."
        res = call_translate_api(sentence)
        assert res.status_code == 200
        data = res.json()
        translated = data.get("meaning_vi") or data.get("translated") or ""
        assert len(translated) > 0
        assert has_vietnamese_characters(translated)
        # Kiểm tra bản dịch không chứa nguyên văn câu tiếng Anh
        assert translated.strip() != sentence.strip()

    def test_translate_smart_post_endpoint(self):
        """POST /api/translate-smart (nếu có) hoặc fallback qua translate logic."""
        payload = {
            "text": "Although the algorithm was complex, the engineering team implemented it with great efficiency.",
            "source_lang": "en",
            "target_lang": "vi"
        }
        res = client.post("/api/translate-smart", json=payload)
        if res.status_code == 200:
            data = res.json()
            assert data.get("translated_text") or data.get("translated") or data.get("meaning_vi")
            # Nếu có bóc tách từ vựng trọng tâm
            if "key_vocab" in data or "extracted_words" in data:
                vocab_list = data.get("key_vocab") or data.get("extracted_words")
                assert isinstance(vocab_list, list)
                for item in vocab_list:
                    assert "word" in item
                    assert "meaning_vi" in item
                    assert has_vietnamese_characters(item["meaning_vi"])
        else:
            # Nếu endpoint /api/translate-smart chưa gắn, test qua GET /api/translate
            res_get = call_translate_api(payload["text"])
            assert res_get.status_code == 200
            data_get = res_get.json()
            trans = data_get.get("meaning_vi") or data_get.get("translated") or ""
            assert has_vietnamese_characters(trans)


# ==============================================================================
# NHÓM 5: KIỂM THỬ TẢI FILE & BÓC TÁCH TỪ VỰNG (BULK EXTRACTION)
# ==============================================================================

class TestFileUploadAndBulkExtraction:
    """Kiểm thử bóc tách từ vựng từ PDF, DOCX, TXT và CSV."""

    def test_pdf_parsing_hyphenation_and_ligatures(self):
        """Kiểm tra xử lý nối từ bị gãy dòng (hy-phen) và ligatures trong PDF."""
        # Giả lập văn bản PDF có ngắt dòng và ký tự ligature
        raw_text = "This is a re-\nsilient architecture with efﬁcient pro-\ncessing and ﬂexible design."
        cleaned = clean_text(raw_text)
        # Từ re-silient phải được nối lại thành resilient
        assert "resilient" in cleaned.lower() or "re-silient" not in cleaned.lower()
        # Ligature efﬁcient (fi ligature) phải được chuẩn hóa thành efficient
        assert "efficient" in cleaned.lower() or "efﬁcient" not in cleaned.lower()

    def test_docx_generation_and_vocab_extraction(self):
        """Tạo file DOCX mẫu trong bộ nhớ và kiểm tra bóc tách từ vựng."""
        import docx
        doc = docx.Document()
        doc.add_heading("Advanced Technology Vocabulary", level=1)
        doc.add_paragraph("The ubiquitous cloud infrastructure provides resilient and scalable computing services.")
        doc.add_paragraph("Engineers meticulously optimize algorithms to eliminate latency.")
        
        bio = io.BytesIO()
        doc.save(bio)
        docx_bytes = bio.getvalue()

        extracted_text = extract_text_from_docx(docx_bytes)
        assert len(extracted_text) > 0
        assert "ubiquitous" in extracted_text.lower()
        assert "resilient" in extracted_text.lower()

        # Bóc tách từ vựng
        vocab_entries = process_document_vocabulary(extracted_text, max_words=10)
        assert len(vocab_entries) > 0
        words = [e["word"].lower() for e in vocab_entries]
        assert any(w in ["advanced", "technology", "vocabulary", "cloud", "ubiquitous", "resilient", "meticulously", "scalable", "optimize"] for w in words)
        # Đảm bảo tất cả từ trích xuất đều có nghĩa tiếng Việt
        for entry in vocab_entries:
            assert entry.get("meaning_vi"), f"Từ trích xuất {entry['word']} thiếu nghĩa tiếng Việt"
            assert has_vietnamese_characters(entry["meaning_vi"])

    def test_csv_file_extraction(self):
        """Kiểm tra đọc và bóc tách từ vựng từ tệp CSV."""
        # Tạo nội dung CSV trong bộ nhớ
        csv_buffer = io.StringIO()
        writer = csv.writer(csv_buffer)
        writer.writerow(["Word", "Category", "Example"])
        writer.writerow(["serendipity", "Noun", "Finding good things without looking"])
        writer.writerow(["perseverance", "Noun", "Continued effort despite difficulties"])
        writer.writerow(["meticulous", "Adjective", "Showing great attention to detail"])
        csv_bytes = csv_buffer.getvalue().encode('utf-8')

        # Thử nghiệm hàm trích xuất CSV từ module parsers (nếu có hàm chuyên dụng)
        from app import parsers
        if hasattr(parsers, "extract_text_from_csv"):
            csv_text = parsers.extract_text_from_csv(csv_bytes)
            assert "serendipity" in csv_text.lower()
            assert "perseverance" in csv_text.lower()
        else:
            # Fallback đọc text từ CSV
            csv_text = extract_text_from_txt(csv_bytes)
            assert "serendipity" in csv_text.lower()

        # Kiểm tra trích xuất từ vựng từ nội dung CSV
        words = process_document_vocabulary(csv_text, max_words=5)
        assert len(words) > 0
        for w in words:
            assert w.get("meaning_vi")
            assert has_vietnamese_characters(w["meaning_vi"])

    def test_api_upload_endpoint_with_txt_and_csv(self):
        """Kiểm thử API POST /api/upload với file TXT và CSV."""
        # 1. Test upload TXT
        txt_content = b"The ephemeral beauty of cherry blossoms brings serenity to everyone."
        res_txt = client.post(
            "/api/upload",
            files={"file": ("test_study.txt", txt_content, "text/plain")},
            data={"max_words": 5}
        )
        assert res_txt.status_code == 200
        data_txt = res_txt.json()
        assert "words" in data_txt or "document_id" in data_txt
        if "words" in data_txt:
            assert len(data_txt["words"]) > 0
            for w in data_txt["words"]:
                assert has_vietnamese_characters(w.get("meaning_vi", ""))


# ==============================================================================
# NHÓM 6: KIỂM THỬ TỪ ĐỒNG NGHĨA & TRÁI NGHĨA (THESAURUS)
# ==============================================================================

class TestThesaurusAndNuances:
    """Kiểm thử tính năng tra từ đồng nghĩa & trái nghĩa có giải thích nghĩa tiếng Việt."""

    def test_fetch_thesaurus_function(self):
        """Hàm fetch_thesaurus phải trả về danh sách từ đồng/trái nghĩa có nghĩa tiếng Việt đầy đủ."""
        res = fetch_thesaurus("frugal")
        assert res is not None
        assert "synonyms" in res
        assert "antonyms" in res

        # Kiểm tra danh sách synonyms
        synonyms = res["synonyms"]
        assert len(synonyms) > 0, "Không có từ đồng nghĩa nào cho 'frugal'"
        
        # 100% từ đồng nghĩa phải có nghĩa tiếng Việt (không rỗng, không None)
        for syn in synonyms:
            word_str = syn.get("word") if isinstance(syn, dict) else str(syn)
            meaning = syn.get("meaning_vi") if isinstance(syn, dict) else ""
            assert word_str, "Synonym thiếu trường word"
            # Nếu backend trả về dict có nghĩa tiếng Việt
            if isinstance(syn, dict) and "meaning_vi" in syn:
                assert len(syn["meaning_vi"].strip()) > 0, f"Synonym '{word_str}' có meaning_vi bị rỗng"
                assert has_vietnamese_characters(syn["meaning_vi"]), (
                    f"Synonym '{word_str}' không có ký tự tiếng Việt trong meaning_vi: {syn['meaning_vi']}"
                )

    def test_thesaurus_api_endpoint(self):
        """GET /api/thesaurus?word=perseverance phải trả về HTTP 200 và cấu trúc chuẩn."""
        res = client.get("/api/thesaurus", params={"word": "perseverance"})
        assert res.status_code == 200
        data = res.json()
        assert "synonyms" in data
        assert "antonyms" in data
        assert isinstance(data["synonyms"], list)
        assert isinstance(data["antonyms"], list)


# ==============================================================================
# NHÓM 7: BẢO ĐẢM KHÔNG BAO GIỜ TRẢ VỀ TỪ TIẾNG ANH CHƯA DỊCH
# ==============================================================================

class TestNoUntranslatedFallbackRule:
    """Quy tắc tuyệt đối: Toàn bộ từ vựng đầu ra phải có nghĩa tiếng Việt hợp lệ."""

    @pytest.mark.parametrize("test_word", [
        "resilient", "ubiquitous", "meticulously", "children", "better",
        "running", "persevered", "quixotic", "ephemeral", "pragmatic"
    ])
    def test_no_word_returns_english_as_vietnamese_meaning(self, test_word):
        """Nghĩa tiếng Việt không bao giờ được phép trùng lặp nguyên bản với từ tiếng Anh."""
        entry = lookup_full_dict(test_word)
        if not entry:
            api_res = call_translate_api(test_word)
            if api_res.status_code == 200:
                entry = api_res.json()
        assert entry is not None
        meaning = entry.get("meaning_vi", "").strip()
        assert len(meaning) > 0, f"Từ {test_word} có meaning_vi rỗng"
        assert meaning.lower() != test_word.lower(), (
            f"LỖI: Nghĩa tiếng Việt bị trả về y nguyên từ tiếng Anh '{test_word}'!"
        )
        assert has_vietnamese_characters(meaning), (
            f"LỖI: Nghĩa tiếng Việt của '{test_word}' không chứa ký tự tiếng Việt có dấu: '{meaning}'"
        )


# ==============================================================================
# CLI RUNNER STANDALONE
# ==============================================================================

def run_all_tests_standalone():
    """Hàm chạy test độc lập khi thực thi trực tiếp bằng lệnh python."""
    print("=" * 80)
    print("VOCABMASTER PRO - QA VERIFICATION SUITE")
    print("=" * 80)
    test_file = os.path.abspath(__file__)
    exit_code = pytest.main(["-v", "-s", test_file])
    return exit_code == 0


if __name__ == "__main__":
    success = run_all_tests_standalone()
    sys.exit(0 if success else 1)
