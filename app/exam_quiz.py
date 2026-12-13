"""Collocation Cloze and Trap Quiz (CLOSEST/OPPOSITE) logic."""
import re
from typing import Any, Dict

CLOZE_STOP = {
    "a",
    "an",
    "the",
    "of",
    "to",
    "in",
    "on",
    "at",
    "for",
    "one's",
    "someone",
    "something",
}


def _norm_stop_token(tok: str) -> str:
    return tok.strip(".,!?;:\"'()[]").lower().replace("\u2019", "'")


def pick_cloze_token(phrase: str, pos_raw: str) -> Dict[str, Any]:
    """
    Pick which token to blank out in a phrase/collocation for Collocation Cloze.
    Hyphens are preserved inside tokens (split on whitespace only).
    Rules:
      - phr.v: last token (usually particle/preposition)
      - idiom: last token not in CLOZE_STOP (fallback last token)
      - n.p, adj.p, v.p (and default): first token not in CLOZE_STOP (fallback first token)
    """
    raw = (phrase or "").strip()
    tokens = raw.split()
    if not tokens:
        return {"index": 0, "answer": "", "masked": "____"}

    pos_norm = (pos_raw or "").strip().lower()
    idx = 0

    if pos_norm == "phr.v":
        idx = len(tokens) - 1
    elif pos_norm == "idiom":
        idx = len(tokens) - 1
        for i in range(len(tokens) - 1, -1, -1):
            if _norm_stop_token(tokens[i]) not in CLOZE_STOP:
                idx = i
                break
    else:
        idx = 0
        for i, tok in enumerate(tokens):
            if _norm_stop_token(tok) not in CLOZE_STOP:
                idx = i
                break

    answer = tokens[idx]
    masked_tokens = list(tokens)
    masked_tokens[idx] = "____"
    return {
        "index": idx,
        "answer": answer,
        "masked": " ".join(masked_tokens),
    }


def normalize_en_spelling(text: str) -> str:
    """Normalize UK/US spelling variants (ize->ise, yze->yse, or$->our) after trim+lower."""
    s = (text or "").strip().lower()
    s = re.sub(r"ize\b", "ise", s)
    s = re.sub(r"izes\b", "ises", s)
    s = re.sub(r"ized\b", "ised", s)
    s = re.sub(r"izing\b", "ising", s)
    s = re.sub(r"yze\b", "yse", s)
    s = re.sub(r"yzes\b", "yses", s)
    s = re.sub(r"yzed\b", "ysed", s)
    s = re.sub(r"yzing\b", "ysing", s)
    s = re.sub(r"or\b", "our", s)
    return s


def check_cloze_answer(user_input: str, expected: str) -> bool:
    """Grade a Collocation Cloze answer accepting UK/US spelling variants."""
    u = normalize_en_spelling(user_input)
    e = normalize_en_spelling(expected)
    return bool(u) and u == e
