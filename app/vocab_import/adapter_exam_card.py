"""Adapter for vertical exam-card vocabulary documents (e.g., Unit 5 format)."""
import os
import re
from typing import Any, Dict, List, Optional, Tuple

from app.vocab_engine import BUILTIN_VOCAB_DB, normalize_pos
from app.vocab_import.labels import (
    PHRASE_POS,
    parse_labeled_line,
    slugify_deck,
    slugify_section,
    split_term_list,
)
from app.vocab_import.schema import normalize_entry

HEAD_RE = re.compile(r"^\s*(\d+)\.\s+(.+?)\s{2,}(/[^/]+/)\s{2,}\(([^)]+)\)\s*$")
DECK_RE = re.compile(r"MÃ ĐỀ\s*(\d{3})")
SECTION_RE = re.compile(r"^\s*(\d)\.(\d)\.\s*(.*)$")
Q_RE = re.compile(r"\bQ(\d{1,2})\b")
META_RE = re.compile(r"distractor|correct (?:synonym|antonym) option|đáp án", re.I)
ROLE_RE = re.compile(
    r"correct (synonym|antonym) option [A-D] for [\"'“]?([\w'\-]+(?:\s+[\w'\-]+)*?)[\"'”]?\s+in\s+(Q\d+)",
    re.I,
)
ROLE_VI_RE = re.compile(
    r"đáp án (đồng|trái) nghĩa.*?với\s+[\"'“]?([\w'\-]+(?:\s+[\w'\-]+)*?)[\"'”]?\s+trong\s+(Q\d+)",
    re.I,
)
ALSO_DE_RE = re.compile(r"Đề\s*0?(\d+)", re.I)
ALSO_SPLIT_RE = re.compile(r"\|\s*Cũng gặp ở:\s*", re.I)
LOC_PREFIX_RE = re.compile(r"^Vị trí:\s*", re.I)
CTX_PREFIX_RE = re.compile(r"^Ngữ cảnh:\s*", re.I)

POS_MAP = {
    "n": "noun",
    "v": "verb",
    "adj": "adjective",
    "adv": "adverb",
    "n.p": "noun phrase",
    "phr.v": "phrasal verb",
    "idiom": "idiom",
    "adj.p": "phrase",
    "v.p": "phrase",
}

_STANDARD_SECTIONS = {
    "1": ("part1_4", "Part 1–4"),
    "2": ("reading1", "Reading 1"),
    "3": ("reading2", "Reading 2"),
}


def looks_like_exam_vocab(lines: List[str]) -> bool:
    """Return True if lines contain >=5 vertical exam-card headers and a synonyms label."""
    if not lines:
        return False
    head_count = 0
    has_syn_label = False
    for line in lines:
        if HEAD_RE.match(line):
            head_count += 1
        else:
            key, _ = parse_labeled_line(line)
            if key == "synonyms":
                has_syn_label = True
        if head_count >= 5 and has_syn_label:
            return True
    return False


def _resolve_section(minor: str, title_rest: str) -> Tuple[str, str]:
    rest_clean = (title_rest or "").strip()
    low = rest_clean.lower()
    if minor == "1" and ("part 1" in low or not rest_clean):
        return _STANDARD_SECTIONS["1"]
    if minor == "2" and ("reading 1" in low or not rest_clean):
        return _STANDARD_SECTIONS["2"]
    if minor == "3" and ("reading 2" in low or not rest_clean):
        return _STANDARD_SECTIONS["3"]
    if minor in _STANDARD_SECTIONS and not rest_clean:
        return _STANDARD_SECTIONS[minor]
    label = re.sub(r"\s*\(\d+\s*mục\)\s*$", "", rest_clean, flags=re.I).strip()[:60]
    slug = slugify_section(label) or f"section_{minor}"
    return slug, label or slug


def _parse_location_and_context(line: str) -> Dict[str, Any]:
    """Parse a 'Vị trí: ... • Ngữ cảnh: ...' line."""
    if "•" in line:
        left_raw, right_raw = line.rsplit("•", 1)
    else:
        left_raw, right_raw = line, ""

    left_no_prefix = LOC_PREFIX_RE.sub("", left_raw.strip()).strip()
    split_parts = ALSO_SPLIT_RE.split(left_no_prefix, maxsplit=1)
    location = split_parts[0].strip()
    also_raw = split_parts[1].strip() if len(split_parts) > 1 else ""
    also_nums = list(dict.fromkeys(ALSO_DE_RE.findall(also_raw)))

    questions = list(dict.fromkeys(f"Q{q}" for q in Q_RE.findall(location)))

    ctx = CTX_PREFIX_RE.sub("", right_raw.strip()).strip()
    if len(ctx) >= 2 and (
        (ctx[0] == '"' and ctx[-1] == '"')
        or (ctx[0] == "“" and ctx[-1] == "”")
    ):
        ctx = ctx[1:-1].strip()

    example_sentence = ""
    exam_note = ""
    exam_role = ""
    exam_anchor = ""

    if ctx:
        if META_RE.search(ctx):
            exam_note = ctx
            m_en = ROLE_RE.search(ctx)
            m_vi = ROLE_VI_RE.search(ctx) if not m_en else None
            if m_en:
                kind = m_en.group(1).lower()
                exam_role = "answer_syn" if kind == "synonym" else "answer_ant"
                exam_anchor = re.sub(r"\s+", " ", m_en.group(2).strip()).lower()
                q_tok = m_en.group(3).upper()
                if q_tok not in questions:
                    questions.append(q_tok)
            elif m_vi:
                kind = m_vi.group(1).lower()
                exam_role = "answer_syn" if kind == "đồng" else "answer_ant"
                exam_anchor = re.sub(r"\s+", " ", m_vi.group(2).strip()).lower()
                q_tok = m_vi.group(3).upper()
                if q_tok not in questions:
                    questions.append(q_tok)
            elif "distractor" in ctx.lower():
                exam_role = "distractor"
        else:
            example_sentence = ctx
            exam_role = "target"

    return {
        "location": location,
        "also_nums": also_nums,
        "questions": questions,
        "example_sentence": example_sentence,
        "exam_note": exam_note,
        "exam_role": exam_role,
        "exam_anchor": exam_anchor,
    }


def parse_exam_vocab(lines: List[str], default_deck: str = "exam", *, normalize: bool = True) -> List[Dict[str, Any]]:
    """Parse vertical exam-card lines into canonical (or raw when normalize=False) vocabulary entries."""
    current_deck = ""
    current_deck_label = ""
    current_section = ""
    current_section_label = ""

    raw_entries: List[Dict[str, Any]] = []
    current: Optional[Dict[str, Any]] = None

    def _flush() -> None:
        nonlocal current
        if current is not None:
            raw_entries.append(current)
            current = None

    for raw_line in lines:
        line = (raw_line or "").rstrip()
        if not line.strip():
            continue

        m_deck = DECK_RE.search(line)
        if m_deck:
            _flush()
            code = m_deck.group(1)
            current_deck = code
            current_deck_label = f"Mã đề {code}"
            current_section = ""
            current_section_label = ""
            continue

        m_sec = SECTION_RE.match(line)
        if m_sec:
            _flush()
            minor = m_sec.group(2)
            rest = m_sec.group(3)
            current_section, current_section_label = _resolve_section(minor, rest)
            continue

        m_head = HEAD_RE.match(line)
        if m_head:
            _flush()
            word = m_head.group(2).strip()
            ipa = m_head.group(3).strip()
            pos_raw = m_head.group(4).strip()
            pos = POS_MAP.get(pos_raw.lower(), normalize_pos(pos_raw))
            deck_slug = current_deck or slugify_deck(default_deck)
            deck_lbl = current_deck_label or deck_slug
            current = {
                "word": word,
                "ipa": ipa,
                "pos": pos,
                "pos_raw": pos_raw,
                "meaning_vi": "",
                "example_sentence": "",
                "example_vi": "",
                "synonyms": [],
                "antonyms": [],
                "exam_note": "",
                "exam_role": "",
                "exam_anchor": "",
                "cefr_level": "",
                "distractors": [],
                "_deck": deck_slug,
                "_deck_label": deck_lbl,
                "_section": current_section,
                "_section_label": current_section_label,
                "_location": "",
                "_questions": [],
                "_also_nums": [],
            }
            continue

        if current is None:
            continue

        stripped = line.strip()
        if LOC_PREFIX_RE.match(stripped):
            parsed_loc = _parse_location_and_context(stripped)
            current["_location"] = parsed_loc["location"]
            current["_questions"] = parsed_loc["questions"]
            current["_also_nums"] = parsed_loc["also_nums"]
            current["example_sentence"] = parsed_loc["example_sentence"]
            current["exam_note"] = parsed_loc["exam_note"]
            current["exam_role"] = parsed_loc["exam_role"]
            current["exam_anchor"] = parsed_loc["exam_anchor"]
            continue

        label_key, label_val = parse_labeled_line(stripped)
        if label_key == "meaning":
            current["meaning_vi"] = label_val
        elif label_key == "synonyms":
            current["synonyms"] = split_term_list(label_val)
        elif label_key == "antonyms":
            current["antonyms"] = split_term_list(label_val)

    _flush()

    # Determine whether all decks in the file follow the 50x pattern for also_in mapping
    file_decks = {e["_deck"] for e in raw_entries if e.get("_deck")}
    all_50x = bool(file_decks) and all(re.match(r"^50\d$", d) for d in file_decks)

    normalized: List[Dict[str, Any]] = []
    for item in raw_entries:
        also_slugs: List[str] = []
        for num in item.pop("_also_nums", []):
            n_int = int(num)
            if re.match(r"^50\d$", num):
                also_slugs.append(num)
            elif all_50x and 0 <= n_int <= 9:
                also_slugs.append(f"50{n_int}")
            else:
                also_slugs.append(slugify_deck(f"de-{n_int:02d}"))

        ref = {
            "deck": item.pop("_deck"),
            "deck_label": item.pop("_deck_label"),
            "section": item.pop("_section"),
            "section_label": item.pop("_section_label"),
            "location": item.pop("_location"),
            "questions": item.pop("_questions"),
            "also_in": also_slugs,
        }
        item["exam_refs"] = [ref]

        # Exam card defaults to B2 when word is not in BUILTIN_VOCAB_DB
        w_low = item["word"].strip().lower()
        if w_low not in BUILTIN_VOCAB_DB and not item.get("cefr_level"):
            item["cefr_level"] = "B2"

        if normalize:
            norm = normalize_entry(item, default_cefr="B2")
            if norm is not None:
                normalized.append(norm)
        else:
            normalized.append(item)

    return normalized


class ExamCardAdapter:
    """Adapter for structured vertical exam-card documents."""

    name = "exam_card"

    def score(self, src: Any) -> float:
        lines = getattr(src, "lines", None) or []
        if not looks_like_exam_vocab(lines):
            return 0.0
        return 0.95

    def parse(self, src: Any) -> List[Dict[str, Any]]:
        lines = getattr(src, "lines", None) or []
        stem = os.path.splitext(getattr(src, "filename", "") or "exam")[0]
        return parse_exam_vocab(lines, default_deck=stem or "exam", normalize=False)


__all__ = [
    "HEAD_RE",
    "DECK_RE",
    "SECTION_RE",
    "Q_RE",
    "META_RE",
    "ROLE_RE",
    "ROLE_VI_RE",
    "POS_MAP",
    "PHRASE_POS",
    "looks_like_exam_vocab",
    "parse_exam_vocab",
    "ExamCardAdapter",
]
