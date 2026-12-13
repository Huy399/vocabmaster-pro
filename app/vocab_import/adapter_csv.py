"""Adapter for enriched CSV files with synonym/antonym/deck headers."""
import os
from typing import Any, Dict, List

from app.vocab_import.labels import (
    match_label_key,
    slugify_deck,
    slugify_section,
    split_term_list,
)
from app.vocab_import.schema import normalize_entry


def _map_csv_headers(rows: List[Dict[str, Any]]) -> Dict[str, str]:
    col_map: Dict[str, str] = {}
    if not rows:
        return col_map
    first = rows[0]
    if not isinstance(first, dict):
        return col_map
    for raw_key in first.keys():
        if raw_key is None:
            continue
        mapped = match_label_key(str(raw_key))
        if mapped and mapped not in col_map:
            col_map[mapped] = raw_key
    return col_map


class CsvAdapter:
    """Adapter for CSV files with extended vocabulary columns (synonyms, antonyms, deck, etc.)."""

    name = "csv"

    def score(self, src: Any) -> float:
        ext = (getattr(src, "ext", "") or "").lower()
        csv_rows = getattr(src, "csv_rows", None)
        if ext != ".csv" or not csv_rows:
            return 0.0

        col_map = _map_csv_headers(csv_rows)
        if "word" not in col_map:
            return 0.0
        if "meaning" not in col_map and "synonyms" not in col_map:
            return 0.0

        # Defer plain word,meaning CSVs (score 0.5 < 0.6) to the legacy CSV engine
        # unless extended columns (synonyms / antonyms / deck) are present.
        if any(k in col_map for k in ("synonyms", "antonyms", "deck")):
            return 0.9
        return 0.5

    def parse(self, src: Any) -> List[Dict[str, Any]]:
        csv_rows = getattr(src, "csv_rows", None) or []
        if not csv_rows:
            return []
        col_map = _map_csv_headers(csv_rows)
        if "word" not in col_map:
            return []

        filename = getattr(src, "filename", "") or "csv"
        file_stem = os.path.splitext(filename)[0] or "csv"
        default_deck_slug = slugify_deck(file_stem)

        def _val(row: Dict[str, Any], key: str) -> str:
            orig_key = col_map.get(key)
            if not orig_key:
                return ""
            v = row.get(orig_key)
            return str(v or "").strip()

        entries: List[Dict[str, Any]] = []
        for row in csv_rows:
            if not isinstance(row, dict):
                continue
            word = _val(row, "word")
            if not word:
                continue
            raw_deck = _val(row, "deck")
            deck_slug = slugify_deck(raw_deck) if raw_deck else default_deck_slug
            deck_label = (raw_deck or file_stem)[:60]

            raw_section = _val(row, "section")
            section_slug = slugify_section(raw_section) if raw_section else ""
            section_label = raw_section[:60] if raw_section else ""

            raw_entry = {
                "word": word,
                "ipa": _val(row, "ipa"),
                "pos_raw": _val(row, "pos"),
                "pos": _val(row, "pos"),
                "meaning_vi": _val(row, "meaning"),
                "example_sentence": _val(row, "example"),
                "synonyms": split_term_list(_val(row, "synonyms")),
                "antonyms": split_term_list(_val(row, "antonyms")),
                "cefr_level": _val(row, "cefr"),
                "exam_refs": [
                    {
                        "deck": deck_slug,
                        "deck_label": deck_label,
                        "section": section_slug,
                        "section_label": section_label,
                        "location": _val(row, "location"),
                        "questions": [],
                        "also_in": [],
                    }
                ],
            }
            norm = normalize_entry(raw_entry)
            if norm is not None:
                entries.append(norm)

        return entries
