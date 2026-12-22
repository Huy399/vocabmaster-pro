"""Adapter for inline text vocabulary lists ('word (pos) /ipa/: meaning' + Syn:/Ant: lines)."""
import os
import re
from typing import Any, Dict, List, Optional

from app.vocab_import.labels import (
    parse_labeled_line,
    slugify_deck,
    slugify_section,
    split_term_list,
)

INLINE_RE = re.compile(
    r"^\s*(?:\d+[.)]\s*)?([A-Za-z][A-Za-z'\- ]{0,40}?)\s*(?:\(([^)]{1,15})\))?\s*(/[^/]+/|\[[^\]]+\])?(?:\s*:\s*|\s+[\-–]\s+)(.+)$"
)

DECK_HEADING_RE = re.compile(
    r"^\s*(?:#{1,3}\s+(.+)|((?:Unit|Lesson|Đề|Bài|Chapter)\s+[A-Za-z0-9_.\- ]{1,30}))\s*$",
    re.IGNORECASE,
)


def _extract_deck_heading(line: str) -> Optional[str]:
    stripped = (line or "").strip()
    if not stripped:
        return None
    # Avoid treating inline definitions like "Unit 1: meaning..." with Syn/Ant as headings only if no long colon body
    if stripped.startswith("#"):
        heading = stripped.lstrip("#").strip()
        return heading or None
    m = DECK_HEADING_RE.match(stripped)
    if m:
        return (m.group(1) or m.group(2) or "").strip()
    return None


class InlineAdapter:
    """Adapter for inline vocabulary lists with optional Syn:/Ant:/Example: follow-up lines."""

    name = "inline"

    def score(self, src: Any) -> float:
        lines = getattr(src, "lines", None) or []
        if not lines:
            return 0.0

        inline_hits = 0
        has_syn_or_ant = False

        for line in lines:
            stripped = (line or "").strip()
            if not stripped:
                continue
            m_inline = INLINE_RE.match(stripped)
            if m_inline and (m_inline.group(2) or m_inline.group(3)):
                inline_hits += 1
                continue
            label_key, _ = parse_labeled_line(stripped)
            if label_key in ("synonyms", "antonyms"):
                has_syn_or_ant = True
                continue
            if label_key is not None:
                continue
            if _extract_deck_heading(stripped):
                continue
            if m_inline:
                inline_hits += 1

        if inline_hits >= 5 and has_syn_or_ant:
            return 0.85
        return 0.0

    def parse(self, src: Any) -> List[Dict[str, Any]]:
        lines = getattr(src, "lines", None) or []
        filename = getattr(src, "filename", "") or "inline"
        file_stem = os.path.splitext(filename)[0] or "inline"

        current_deck_slug = slugify_deck(file_stem)
        current_deck_label = file_stem[:60]
        current_section_slug = ""
        current_section_label = ""

        raw_entries: List[Dict[str, Any]] = []
        current: Optional[Dict[str, Any]] = None

        def _flush() -> None:
            nonlocal current
            if current is not None:
                raw_entries.append(current)
                current = None

        for raw_line in lines:
            stripped = (raw_line or "").strip()
            if not stripped:
                continue

            # 0. Inline entry with explicit POS or IPA takes priority over label/heading heuristics
            m_inline = INLINE_RE.match(stripped)
            if not (m_inline and (m_inline.group(2) or m_inline.group(3))):
                # 1. Check labeled continuation / section line (Syn:, Ant:, Example:, Section:, etc.)
                label_key, label_val = parse_labeled_line(stripped)
                if label_key is not None:
                    if label_key == "section":
                        _flush()
                        current_section_slug = slugify_section(label_val)
                        current_section_label = label_val[:60]
                        continue
                    if current is not None:
                        if label_key == "synonyms":
                            current["synonyms"].extend(split_term_list(label_val))
                        elif label_key == "antonyms":
                            current["antonyms"].extend(split_term_list(label_val))
                        elif label_key == "example":
                            current["example_sentence"] = label_val
                        elif label_key == "meaning" and not current.get("meaning_vi"):
                            current["meaning_vi"] = label_val
                        elif label_key == "ipa" and not current.get("ipa"):
                            current["ipa"] = label_val
                        elif label_key == "pos" and not current.get("pos_raw"):
                            current["pos_raw"] = label_val
                            current["pos"] = label_val
                        elif label_key == "cefr":
                            current["cefr_level"] = label_val
                        elif label_key == "location":
                            current["exam_refs"][0]["location"] = label_val
                    continue

                # 2. Check deck heading (# Title, Unit x, Lesson x, Đề x)
                heading = _extract_deck_heading(stripped)
                if heading:
                    _flush()
                    current_deck_slug = slugify_deck(heading)
                    current_deck_label = heading[:60]
                    current_section_slug = ""
                    current_section_label = ""
                    continue

            # 3. Check inline vocabulary entry line
            if m_inline:
                _flush()
                word = m_inline.group(1).strip()
                pos_raw = (m_inline.group(2) or "").strip()
                ipa = (m_inline.group(3) or "").strip()
                meaning = m_inline.group(4).strip()
                current = {
                    "word": word,
                    "ipa": ipa,
                    "pos_raw": pos_raw,
                    "pos": pos_raw,
                    "meaning_vi": meaning,
                    "example_sentence": "",
                    "synonyms": [],
                    "antonyms": [],
                    "cefr_level": "",
                    "exam_refs": [
                        {
                            "deck": current_deck_slug,
                            "deck_label": current_deck_label,
                            "section": current_section_slug,
                            "section_label": current_section_label,
                            "location": "",
                            "questions": [],
                            "also_in": [],
                        }
                    ],
                }

        _flush()
        return raw_entries
