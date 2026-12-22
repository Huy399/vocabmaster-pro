"""Shared label aliases, POS normalization, and slug helpers for vocabulary import adapters."""
import re
import unicodedata
from typing import Optional, Tuple

LABELS = {
    "meaning":  ["nghĩa tiếng việt", "nghĩa", "meaning", "vietnamese", "vi", "định nghĩa"],
    "synonyms": ["đồng nghĩa (synonyms)", "đồng nghĩa", "từ đồng nghĩa", "synonyms", "synonym", "syn", "≈", "="],
    "antonyms": ["trái nghĩa (antonyms)", "trái nghĩa", "từ trái nghĩa", "antonyms", "antonym", "ant", "≠", "opp"],
    "example":  ["ngữ cảnh", "ví dụ", "example", "context", "e.g.", "ex"],
    "location": ["vị trí", "location", "source"],
    "word":     ["word", "từ vựng", "từ", "vocabulary", "term", "headword"],
    "ipa":      ["ipa", "phiên âm", "pronunciation"],
    "pos":      ["pos", "từ loại", "loại từ", "part of speech", "type"],
    "deck":     ["deck", "đề", "mã đề", "unit", "bài", "lesson"],
    "section":  ["section", "phần", "part"],
    "cefr":     ["cefr", "level", "cấp độ"],
}

LIST_SPLIT_RE = re.compile(r"\s*[,;/]\s*")

PHRASE_POS = {"n.p", "phr.v", "idiom", "adj.p", "v.p"}

POS_RAW_ALIASES = {
    "n": "n",
    "n.": "n",
    "noun": "n",
    "v": "v",
    "v.": "v",
    "verb": "v",
    "adj": "adj",
    "adj.": "adj",
    "adjective": "adj",
    "adv": "adv",
    "adv.": "adv",
    "adverb": "adv",
    "n.p": "n.p",
    "n.p.": "n.p",
    "np": "n.p",
    "noun phrase": "n.p",
    "phr.v": "phr.v",
    "phr.v.": "phr.v",
    "phr v": "phr.v",
    "phrv": "phr.v",
    "pv": "phr.v",
    "phrasal verb": "phr.v",
    "idiom": "idiom",
    "idioms": "idiom",
    "idm": "idiom",
    "adj.p": "adj.p",
    "adj.p.": "adj.p",
    "adj p": "adj.p",
    "adjp": "adj.p",
    "adjective phrase": "adj.p",
    "v.p": "v.p",
    "v.p.": "v.p",
    "vp": "v.p",
    "v p": "v.p",
    "verb phrase": "v.p",
    "prep": "prep",
    "preposition": "prep",
    "conj": "conj",
    "conjunction": "conj",
    "pron": "pron",
    "pronoun": "pron",
}

POS_TO_CANONICAL = {
    "n": "noun",
    "v": "verb",
    "adj": "adjective",
    "adv": "adverb",
    "n.p": "noun phrase",
    "phr.v": "phrasal verb",
    "idiom": "idiom",
    "adj.p": "phrase",
    "v.p": "phrase",
    "prep": "preposition",
    "conj": "conjunction",
    "pron": "pronoun",
}

# Precomputed lookup structures from LABELS
_EXACT_LABEL_MAP = {}
_PREFIX_ALIAS_LIST = []  # sorted longest-first for greedy prefix matching

for _canonical_key, _aliases in LABELS.items():
    for _alias in _aliases:
        _norm = _alias.strip().lower()
        _EXACT_LABEL_MAP[_norm] = _canonical_key
        _PREFIX_ALIAS_LIST.append((_norm, _canonical_key))

_PREFIX_ALIAS_LIST.sort(key=lambda item: len(item[0]), reverse=True)

_SYMBOL_ALIASES = {"≈", "=", "≠"}

DECK_SLUG_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\- ]{0,29}$")
DECK_COMPACT_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9_.\-]{0,29}$")
SECTION_SLUG_RE = re.compile(r"^[a-z0-9_]{1,30}$")


def normalize_pos_raw(raw: str) -> str:
    """Normalize a raw POS label using alias table."""
    if not raw:
        return ""
    cleaned = re.sub(r"\s+", " ", str(raw).strip().lower()).strip("()[]")
    if cleaned in POS_RAW_ALIASES:
        return POS_RAW_ALIASES[cleaned]
    no_dot = cleaned.rstrip(".")
    if no_dot in POS_RAW_ALIASES:
        return POS_RAW_ALIASES[no_dot]
    return cleaned


def match_label_key(label: str) -> Optional[str]:
    """Map a header or label string (case-insensitive, trailing ':' stripped) to a canonical LABELS key."""
    if not label:
        return None
    cleaned = re.sub(r"\s+", " ", str(label).replace("\ufeff", "").strip()).rstrip(":").strip().lower()
    if not cleaned:
        return None
    return _EXACT_LABEL_MAP.get(cleaned)


def parse_labeled_line(line: str) -> Tuple[Optional[str], str]:
    """
    Detect if a line starts with any alias from LABELS (followed by ':' or whitespace for symbol aliases).
    Returns (canonical_key, remainder_text) or (None, "").
    """
    if not line:
        return None, ""
    stripped = line.replace("\ufeff", "").strip()
    if not stripped:
        return None, ""
    low = stripped.lower()

    for alias, key in _PREFIX_ALIAS_LIST:
        if not low.startswith(alias):
            continue
        rest = stripped[len(alias):]
        if alias in _SYMBOL_ALIASES:
            # Symbol aliases may be followed by optional ':' and whitespace
            rest_clean = rest.lstrip()
            if rest_clean.startswith(":"):
                rest_clean = rest_clean[1:].lstrip()
            return key, rest_clean
        # Word aliases require ':' after optional whitespace
        rest_l = rest.lstrip()
        if rest_l.startswith(":"):
            return key, rest_l[1:].strip()

    return None, ""


def split_term_list(raw: str) -> list:
    """Split a synonym/antonym cell or line using LIST_SPLIT_RE."""
    if not raw:
        return []
    parts = LIST_SPLIT_RE.split(str(raw).strip())
    return [p.strip() for p in parts if p and p.strip()]


def _strip_accents(text: str) -> str:
    """Fold Unicode diacritics (including Vietnamese đ/Đ) to ASCII."""
    replaced = text.replace("đ", "d").replace("Đ", "D")
    nfd = unicodedata.normalize("NFD", replaced)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def slugify_deck(text: str, fallback: str = "deck") -> str:
    """
    Produce a valid deck slug matching ^[A-Za-z0-9][A-Za-z0-9_.\\- ]{0,29}$.
    Preserves compact ASCII slugs (e.g. 'IELTS-W1'); lowercases and hyphenates titles with spaces/accents.
    """
    raw = (text or "").strip()
    if raw and DECK_COMPACT_RE.match(raw):
        return raw[:30]
    folded = _strip_accents(raw).lower()
    slug = re.sub(r"[^a-z0-9]+", "-", folded).strip("-")
    slug = slug[:30].strip("-")
    if not slug or not DECK_SLUG_RE.match(slug):
        fb = re.sub(r"[^a-z0-9]+", "-", _strip_accents(fallback).lower()).strip("-")[:30]
        return fb or "deck"
    return slug


def slugify_section(text: str) -> str:
    """Produce a valid section slug matching ^[a-z0-9_]{1,30}$ or '' if empty."""
    raw = (text or "").strip()
    if not raw:
        return ""
    folded = _strip_accents(raw).lower()
    slug = re.sub(r"[^a-z0-9]+", "_", folded).strip("_")
    slug = slug[:30].strip("_")
    if slug and SECTION_SLUG_RE.match(slug):
        return slug
    return ""
