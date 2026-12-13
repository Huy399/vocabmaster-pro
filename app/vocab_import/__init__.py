"""General vocabulary import registry and detection pipeline."""
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional, Protocol, Tuple

from app.vocab_import.adapter_csv import CsvAdapter
from app.vocab_import.adapter_exam_card import ExamCardAdapter
from app.vocab_import.adapter_inline import InlineAdapter
from app.vocab_import.adapter_table import TableAdapter
from app.vocab_import.labels import PHRASE_POS
from app.vocab_import.schema import CANONICAL_KEYS, normalize_entry


class Adapter(Protocol):
    name: str

    def score(self, src: "ImportSource") -> float:
        ...

    def parse(self, src: "ImportSource") -> List[Dict[str, Any]]:
        ...


@dataclass
class ImportSource:
    filename: str
    ext: str
    lines: List[str] = field(default_factory=list)
    tables: List[List[List[str]]] = field(default_factory=list)
    csv_rows: Optional[List[Dict[str, Any]]] = None


ADAPTERS: List[Adapter] = [
    ExamCardAdapter(),
    TableAdapter(),
    CsvAdapter(),
    InlineAdapter(),
]

SCORE_THRESHOLD = 0.6
MAX_REPORT_WARNINGS = 50


def _empty_report(adapter_name: Optional[str] = None) -> Dict[str, Any]:
    return {
        "adapter": adapter_name,
        "total": 0,
        "with_synonyms": 0,
        "with_antonyms": 0,
        "with_both": 0,
        "trap_ready": 0,
        "phrase_count": 0,
        "decks": {},
        "warnings": [],
    }


def detect_and_parse(src: ImportSource) -> Tuple[Optional[str], List[Dict[str, Any]], Dict[str, Any]]:
    """
    Score all registered adapters on `src`, pick the highest scoring adapter >= 0.6,
    normalize every entry through `normalize_entry`, and return `(adapter_name, entries, report)`.
    Returns `(None, [], report)` if no adapter reaches the confidence threshold.
    """
    best_adapter: Optional[Adapter] = None
    best_score = 0.0

    for adapter in ADAPTERS:
        try:
            sc = float(adapter.score(src))
        except Exception:
            sc = 0.0
        if sc > best_score:
            best_score = sc
            best_adapter = adapter

    if best_adapter is None or best_score < SCORE_THRESHOLD:
        return None, [], _empty_report(None)

    raw_entries = best_adapter.parse(src) or []
    entries: List[Dict[str, Any]] = []
    warnings: List[str] = []

    for idx, raw in enumerate(raw_entries, start=1):
        norm = normalize_entry(raw)
        if norm is None:
            if len(warnings) < MAX_REPORT_WARNINGS:
                w_label = str(raw.get("word") if isinstance(raw, dict) else "").strip() or f"#{idx}"
                warnings.append(f"Bỏ qua mục không hợp lệ: {w_label}")
            continue
        if not norm.get("meaning_vi") and len(warnings) < MAX_REPORT_WARNINGS:
            warnings.append(f"Thiếu nghĩa tiếng Việt: {norm['word']}")
        entries.append(norm)

    with_syn = sum(1 for e in entries if e.get("synonyms"))
    with_ant = sum(1 for e in entries if e.get("antonyms"))
    with_both = sum(1 for e in entries if e.get("synonyms") and e.get("antonyms"))
    phrase_count = sum(1 for e in entries if e.get("pos_raw") in PHRASE_POS)

    decks: Dict[str, int] = {}
    for e in entries:
        refs = e.get("exam_refs") or []
        seen_for_entry = set()
        for ref in refs:
            d = ref.get("deck")
            if d and d not in seen_for_entry:
                seen_for_entry.add(d)
                decks[d] = decks.get(d, 0) + 1

    report = {
        "adapter": best_adapter.name,
        "total": len(entries),
        "with_synonyms": with_syn,
        "with_antonyms": with_ant,
        "with_both": with_both,
        "trap_ready": with_both,
        "phrase_count": phrase_count,
        "decks": decks,
        "warnings": warnings[:MAX_REPORT_WARNINGS],
    }
    return best_adapter.name, entries, report


__all__ = [
    "Adapter",
    "ImportSource",
    "ADAPTERS",
    "CANONICAL_KEYS",
    "detect_and_parse",
    "normalize_entry",
]
