"""Canonical vocabulary import schema and entry normalizer."""
import logging
import re
import unicodedata
from typing import Any, Dict, List, Optional

from app.vocab_engine import BUILTIN_VOCAB_DB, is_valid_vocab_word, normalize_pos
from app.vocab_import.labels import (
    POS_TO_CANONICAL,
    _strip_accents,
    normalize_pos_raw,
    slugify_deck,
    slugify_section,
)

logger = logging.getLogger(__name__)

CANONICAL_KEYS = (
    "word",
    "ipa",
    "pos",
    "pos_raw",
    "meaning_vi",
    "example_sentence",
    "example_vi",
    "synonyms",
    "antonyms",
    "exam_note",
    "exam_role",
    "exam_anchor",
    "cefr_level",
    "exam_refs",
    "distractors",
)

VALID_CEFR_LEVELS = {"A1", "A2", "B1", "B2", "C1", "C2"}

# Block Vietnamese-specific letters (ă, â, đ, ê, ô, ơ, ư) and Vietnamese tone marks
# (horn, breve, circumflex, hook above, vowel tilde, dot below, double diacritics, ỳ/ý)
# while allowing standard Western European Latin loanwords (café, naïve, résumé, façade, cliché, fiancé).
_VN_SPECIFIC_NFC_RE = re.compile(
    r"[ăằắẳẵặâầấẩẫậđêềếểễệôồốổỗộơờớởỡợưừứửữựảẻỉỏủỷãẽĩõũỹạẹịọụỵỳý]",
    re.IGNORECASE,
)
_VN_SPECIFIC_NFD_RE = re.compile(
    r"[\u0302\u0306\u0309\u031b\u0323]|[aeiouy]\u0303|[\u0300-\u036f]{2,}",
    re.IGNORECASE,
)
_LATIN_LOAN_LETTERS = "ÀÁÄÅÆÇÈÉËÌÍÏÑÒÓÖØÙÚÜàáäåæçèéëìíïñòóöøùúüÿ"
_TYPO_APOSTROPHE_RE = re.compile(r"[\u2018\u2019\u02bc\u0060\u00b4]")
_TYPO_DASH_RE = re.compile(r"[\u2010\u2011\u2012\u2013\u2014\u2015]")
_IMPORT_SINGLE_WORD_RE = re.compile(
    rf"^[A-Za-z{_LATIN_LOAN_LETTERS}][A-Za-z{_LATIN_LOAN_LETTERS}'\-]{{1,49}}$"
)
_IMPORT_PHRASE_RE = re.compile(
    rf"^[A-Za-z{_LATIN_LOAN_LETTERS}][A-Za-z{_LATIN_LOAN_LETTERS}0-9\s'\-/().,]+$"
)


def _normalize_word_punctuation(word: str) -> str:
    s = unicodedata.normalize("NFC", word)
    s = _TYPO_APOSTROPHE_RE.sub("'", s)
    s = _TYPO_DASH_RE.sub("-", s)
    return re.sub(r"\s+", " ", s.strip())


def is_valid_import_word(word: str) -> bool:
    """
    Validate headword or multi-word phrase/idiom for structured vocabulary import.
    Allows valid structured single words (including Latin loanwords and common English words)
    and multi-word phrases/idioms while rejecting Vietnamese words.
    """
    if not word or not isinstance(word, str):
        return False
    w = _normalize_word_punctuation(word)
    if not w or len(w) < 2 or len(w) > 80:
        return False
    if "<" in w or ">" in w:
        return False
    if _VN_SPECIFIC_NFC_RE.search(w) or _VN_SPECIFIC_NFD_RE.search(unicodedata.normalize("NFD", w)):
        return False
    w_ascii = _strip_accents(w)
    if not re.search(r"[A-Za-z]", w_ascii):
        return False
    wl = w_ascii.lower()
    if "synonym" in wl or "antonym" in wl:
        return False
    if re.search(r"\d", wl):
        return False
    if not re.search(r"[aeiouy]", wl):
        return False
    if " " not in w:
        if is_valid_vocab_word(w):
            return True
        return bool(_IMPORT_SINGLE_WORD_RE.match(w))
    # Multi-word phrase / collocation / idiom
    return bool(_IMPORT_PHRASE_RE.match(w))


def _dedupe_ci(items: List[Any], exclude_lower: set) -> List[str]:
    seen = set(exclude_lower)
    out: List[str] = []
    for item in items:
        s = str(item or "").strip()
        if not s:
            continue
        sl = s.lower()
        if sl in seen:
            continue
        seen.add(sl)
        out.append(s)
    return out


def _normalize_exam_refs(raw_refs: Any) -> List[Dict[str, Any]]:
    if not isinstance(raw_refs, list):
        return []
    out: List[Dict[str, Any]] = []
    seen_keys = set()
    for ref in raw_refs:
        if not isinstance(ref, dict):
            continue
        raw_deck = str(ref.get("deck") or "").strip()
        if not raw_deck:
            continue
        deck = slugify_deck(raw_deck)
        deck_label = str(ref.get("deck_label") or raw_deck).strip()[:60]
        raw_section = str(ref.get("section") or "").strip()
        section = slugify_section(raw_section) if raw_section else ""
        section_label = str(ref.get("section_label") or "").strip()[:60]
        location = str(ref.get("location") or "").strip()
        questions = _dedupe_ci(ref.get("questions") or [], set())
        also_in_raw = ref.get("also_in") or []
        also_in = _dedupe_ci([slugify_deck(str(a)) for a in also_in_raw if str(a or "").strip()], {deck.lower()})

        key = (deck, section)
        if key in seen_keys:
            continue
        seen_keys.add(key)
        item: Dict[str, Any] = {
            "deck": deck,
            "deck_label": deck_label,
            "section": section,
            "section_label": section_label,
            "location": location,
            "questions": questions,
            "also_in": also_in,
        }
        if ref.get("source_doc_id") is not None:
            item["source_doc_id"] = ref["source_doc_id"]
        if ref.get("enriched"):
            item["enriched"] = str(ref["enriched"])
        out.append(item)
    return out


def normalize_entry(raw: Dict[str, Any], default_cefr: str = "B1") -> Optional[Dict[str, Any]]:
    """
    Normalize a raw adapter dict into the canonical vocabulary schema.
    Returns None if word is empty or fails validation.
    """
    if not isinstance(raw, dict):
        return None

    word = _normalize_word_punctuation(str(raw.get("word") or ""))
    if not is_valid_import_word(word):
        return None

    word_lower = word.lower()

    ipa = str(raw.get("ipa") or "").strip()
    pos_raw = normalize_pos_raw(str(raw.get("pos_raw") or raw.get("pos") or ""))
    raw_pos = str(raw.get("pos") or "").strip()
    if pos_raw and pos_raw in POS_TO_CANONICAL:
        pos = POS_TO_CANONICAL[pos_raw]
    elif raw_pos:
        pos = normalize_pos(raw_pos)
    elif pos_raw:
        pos = normalize_pos(pos_raw)
    else:
        pos = ""

    meaning_vi = str(raw.get("meaning_vi") or "").strip()
    example_sentence = str(raw.get("example_sentence") or "").strip()
    example_vi = str(raw.get("example_vi") or "").strip()
    exam_note = str(raw.get("exam_note") or "").strip()
    exam_role = str(raw.get("exam_role") or "").strip()
    exam_anchor = str(raw.get("exam_anchor") or "").strip().lower()

    raw_syns = raw.get("synonyms") if isinstance(raw.get("synonyms"), list) else []
    raw_ants = raw.get("antonyms") if isinstance(raw.get("antonyms"), list) else []

    syns = _dedupe_ci(raw_syns, {word_lower})
    ants = _dedupe_ci(raw_ants, {word_lower})

    # Remove terms appearing in BOTH synonyms and antonyms
    syn_set = {s.lower() for s in syns}
    ant_set = {a.lower() for a in ants}
    overlap = syn_set & ant_set
    if overlap:
        logger.warning(
            "Vocab import overlap for '%s': terms in both synonyms and antonyms removed: %s",
            word,
            sorted(overlap),
        )
        syns = [s for s in syns if s.lower() not in overlap]
        ants = [a for a in ants if a.lower() not in overlap]

    raw_cefr = str(raw.get("cefr_level") or "").strip().upper()
    if raw_cefr in VALID_CEFR_LEVELS:
        cefr_level = raw_cefr
    else:
        builtin_info = BUILTIN_VOCAB_DB.get(word_lower)
        builtin_lvl = str(builtin_info.get("level") or "").upper() if isinstance(builtin_info, dict) else ""
        if builtin_lvl in VALID_CEFR_LEVELS:
            cefr_level = builtin_lvl
        else:
            cefr_level = default_cefr if default_cefr in VALID_CEFR_LEVELS else "B1"

    exam_refs = _normalize_exam_refs(raw.get("exam_refs"))
    raw_distractors = raw.get("distractors") if isinstance(raw.get("distractors"), list) else []
    distractors = _dedupe_ci(raw_distractors, set())

    return {
        "word": word,
        "ipa": ipa,
        "pos": pos,
        "pos_raw": pos_raw,
        "meaning_vi": meaning_vi,
        "example_sentence": example_sentence,
        "example_vi": example_vi,
        "synonyms": syns,
        "antonyms": ants,
        "exam_note": exam_note,
        "exam_role": exam_role,
        "exam_anchor": exam_anchor,
        "cefr_level": cefr_level,
        "exam_refs": exam_refs,
        "distractors": distractors,
    }
