"""Adapter for structured DOCX tables with mapped vocabulary headers."""
import os
from typing import Any, Dict, List, Tuple

from app.vocab_import.labels import (
    match_label_key,
    slugify_deck,
    slugify_section,
    split_term_list,
)


def _map_headers(header_row: List[str]) -> Dict[str, int]:
    col_map: Dict[str, int] = {}
    for idx, cell in enumerate(header_row):
        key = match_label_key(cell)
        if key and key not in col_map:
            col_map[key] = idx
    return col_map


def _find_header_row(table: List[List[str]]) -> Tuple[int, Dict[str, int]]:
    if not table or len(table) < 2:
        return -1, {}
    max_scan = min(3, len(table) - 1)
    for row_idx in range(max_scan):
        col_map = _map_headers(table[row_idx])
        if "word" in col_map and ("meaning" in col_map or "synonyms" in col_map):
            return row_idx, col_map
    return -1, {}


def _is_valid_vocab_table(table: List[List[str]]) -> bool:
    return _find_header_row(table)[0] >= 0


class TableAdapter:
    """Adapter that parses DOCX tables whose header row maps to vocabulary fields via LABELS."""

    name = "table"

    def score(self, src: Any) -> float:
        tables = getattr(src, "tables", None) or []
        if not tables:
            return 0.0
        for tbl in tables:
            if _is_valid_vocab_table(tbl):
                return 0.9
        return 0.0

    def parse(self, src: Any) -> List[Dict[str, Any]]:
        tables = getattr(src, "tables", None) or []
        filename = getattr(src, "filename", "") or "table"
        file_stem = os.path.splitext(filename)[0] or "table"
        default_deck_slug = slugify_deck(file_stem)

        entries: List[Dict[str, Any]] = []
        for tbl in tables:
            hdr_idx, col_map = _find_header_row(tbl)
            if hdr_idx < 0:
                continue

            def _cell(row: List[str], key: str) -> str:
                idx = col_map.get(key)
                if idx is None or idx >= len(row):
                    return ""
                return str(row[idx] or "").strip()

            for row in tbl[hdr_idx + 1:]:
                word = _cell(row, "word")
                if not word:
                    continue
                raw_deck = _cell(row, "deck")
                deck_slug = slugify_deck(raw_deck) if raw_deck else default_deck_slug
                deck_label = (raw_deck or file_stem)[:60]

                raw_section = _cell(row, "section")
                section_slug = slugify_section(raw_section) if raw_section else ""
                section_label = raw_section[:60] if raw_section else ""

                raw_entry = {
                    "word": word,
                    "ipa": _cell(row, "ipa"),
                    "pos_raw": _cell(row, "pos"),
                    "pos": _cell(row, "pos"),
                    "meaning_vi": _cell(row, "meaning"),
                    "example_sentence": _cell(row, "example"),
                    "synonyms": split_term_list(_cell(row, "synonyms")),
                    "antonyms": split_term_list(_cell(row, "antonyms")),
                    "cefr_level": _cell(row, "cefr"),
                    "exam_refs": [
                        {
                            "deck": deck_slug,
                            "deck_label": deck_label,
                            "section": section_slug,
                            "section_label": section_label,
                            "location": _cell(row, "location"),
                            "questions": [],
                            "also_in": [],
                        }
                    ],
                }
                entries.append(raw_entry)

        return entries
