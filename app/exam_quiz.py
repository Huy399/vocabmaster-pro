"""Collocation Cloze and Trap Quiz (CLOSEST/OPPOSITE) logic."""
import html
import random
import re
from typing import Any, Dict, List, Optional, Set, Tuple

from app.vocab_import.labels import PHRASE_POS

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

PHRV_OBJECT_PLACEHOLDERS = {
    "sb",
    "sth",
    "something",
    "someone",
    "somebody",
    "oneself",
    "sb/sth",
    "sth/sb",
}

_FORBIDDEN_META_RE = re.compile(
    r"distractor option|correct (?:synonym|antonym) option|đáp án",
    re.IGNORECASE,
)
_Q_TOKEN_RE = re.compile(r"\bQ(\d{1,2})\b", re.IGNORECASE)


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

    if pos_norm in ("phr.v", "phrasal verb"):
        idx = len(tokens) - 1
        for i in range(len(tokens) - 1, -1, -1):
            if _norm_stop_token(tokens[i]) not in PHRV_OBJECT_PLACEHOLDERS:
                idx = i
                break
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


_UK_TO_US_SPELLING: Dict[str, str] = {
    "colour": "color", "colours": "colors", "coloured": "colored", "colouring": "coloring",
    "colourful": "colorful", "colourless": "colorless",
    "labour": "labor", "labours": "labors", "laboured": "labored", "labouring": "laboring",
    "labourer": "laborer", "labourers": "laborers",
    "favour": "favor", "favours": "favors", "favoured": "favored", "favouring": "favoring",
    "favourite": "favorite", "favourites": "favorites", "favourable": "favorable", "unfavourable": "unfavorable",
    "honour": "honor", "honours": "honors", "honoured": "honored", "honouring": "honoring",
    "honourable": "honorable", "dishonour": "dishonor",
    "humour": "humor", "humours": "humors", "humoured": "humored", "humourless": "humorless",
    "neighbour": "neighbor", "neighbours": "neighbors", "neighbourhood": "neighborhood",
    "neighbourhoods": "neighborhoods", "neighbouring": "neighboring",
    "behaviour": "behavior", "behaviours": "behaviors", "behavioural": "behavioral",
    "flavour": "flavor", "flavours": "flavors", "flavoured": "flavored", "flavouring": "flavoring",
    "harbour": "harbor", "harbours": "harbors", "harboured": "harbored", "harbouring": "harboring",
    "rumour": "rumor", "rumours": "rumors", "rumoured": "rumored",
    "vigour": "vigor", "odour": "odor", "odours": "odors", "odourless": "odorless",
    "armour": "armor", "armoured": "armored", "armoury": "armory",
    "endeavour": "endeavor", "endeavours": "endeavors", "endeavoured": "endeavored", "endeavouring": "endeavoring",
    "saviour": "savior", "saviours": "saviors", "splendour": "splendor",
    "vapour": "vapor", "vapours": "vapors", "parlour": "parlor",
    "tumour": "tumor", "tumours": "tumors", "valour": "valor",
    "clamour": "clamor", "glamour": "glamor", "fervour": "fervor",
    "candour": "candor", "rigour": "rigor", "demeanour": "demeanor",
    "centre": "center", "centres": "centers", "centred": "centered",
    "theatre": "theater", "theatres": "theaters",
    "metre": "meter", "metres": "meters", "kilometre": "kilometer", "kilometres": "kilometers",
    "centimetre": "centimeter", "centimetres": "centimeters", "millimetre": "millimeter", "millimetres": "millimeters",
    "litre": "liter", "litres": "liters", "fibre": "fiber", "fibres": "fibers",
    "calibre": "caliber", "sombre": "somber", "spectre": "specter", "lustre": "luster",
    "defence": "defense", "defences": "defenses", "offence": "offense", "offences": "offenses",
    "pretence": "pretense", "licence": "license", "licences": "licenses",
    "catalogue": "catalog", "catalogues": "catalogs", "dialogue": "dialog", "dialogues": "dialogs",
    "analogue": "analog", "monologue": "monolog", "prologue": "prolog",
    "travelling": "traveling", "travelled": "traveled", "traveller": "traveler", "travellers": "travelers",
    "cancelling": "canceling", "cancelled": "canceled",
    "modelling": "modeling", "modelled": "modeled",
    "labelling": "labeling", "labelled": "labeled",
    "levelling": "leveling", "levelled": "leveled",
    "counselling": "counseling", "counselled": "counseled", "counsellor": "counselor", "counsellors": "counselors",
    "signalling": "signaling", "signalled": "signaled",
    "fuelling": "fueling", "fuelled": "fueled",
    "fulfil": "fulfill", "fulfils": "fulfills", "fulfilment": "fulfillment",
    "enrol": "enroll", "enrols": "enrolls", "enrolment": "enrollment",
    "skilful": "skillful", "wilful": "willful",
    "jewellery": "jewelry", "marvellous": "marvelous",
    "sceptical": "skeptical", "sceptic": "skeptic", "sceptics": "skeptics", "scepticism": "skepticism",
    "grey": "gray", "ageing": "aging",
    "judgement": "judgment", "judgements": "judgments", "acknowledgement": "acknowledgment",
    "programme": "program", "programmes": "programs",
    "plough": "plow", "mould": "mold", "smoulder": "smolder",
    "artefact": "artifact", "artefacts": "artifacts",
    "cosy": "cozy", "tyre": "tire", "tyres": "tires", "kerb": "curb",
    "aluminium": "aluminum", "aeroplane": "airplane", "aeroplanes": "airplanes",
    "pyjamas": "pajamas", "draught": "draft", "draughts": "drafts",
}


def normalize_en_spelling(text: str) -> str:
    """Normalize UK/US spelling variants canonically (parity with frontend normalizeEnSpelling)."""
    s = (text or "").strip().lower()
    s = re.sub(r"\b[a-z]+\b", lambda m: _UK_TO_US_SPELLING.get(m.group(0), m.group(0)), s)
    s = re.sub(r"ize\b", "ise", s)
    s = re.sub(r"izes\b", "ises", s)
    s = re.sub(r"ized\b", "ised", s)
    s = re.sub(r"izing\b", "ising", s)
    s = re.sub(r"ization\b", "isation", s)
    s = re.sub(r"izations\b", "isations", s)
    s = re.sub(r"yze\b", "yse", s)
    s = re.sub(r"yzes\b", "yses", s)
    s = re.sub(r"yzed\b", "ysed", s)
    s = re.sub(r"yzing\b", "ysing", s)
    return s


def check_cloze_answer(user_input: str, expected: str) -> bool:
    """Grade a Collocation Cloze answer accepting UK/US spelling variants."""
    u = normalize_en_spelling(user_input)
    e = normalize_en_spelling(expected)
    return bool(u) and u == e


def _is_clean_term(val: Any) -> bool:
    s = str(val or "").strip()
    if not s:
        return False
    return not bool(_FORBIDDEN_META_RE.search(s))


def _is_single_token(term: str) -> bool:
    return " " not in term.strip()


def _len_ratio_ok(terms: List[str], max_ratio: float = 2.5) -> bool:
    if not terms:
        return False
    lengths = [len(t) for t in terms]
    mn = min(lengths)
    if mn <= 0:
        return False
    return (max(lengths) / mn) <= max_ratio


def _format_stem_html(sentence: str, target_word: str) -> str:
    clean_sent = (sentence or "").strip()
    if not clean_sent or _FORBIDDEN_META_RE.search(clean_sent):
        return ""
    escaped_sent = html.escape(clean_sent, quote=True)
    clean_word = (target_word or "").strip()
    if not clean_word:
        return escaped_sent

    escaped_word = html.escape(clean_word, quote=True)
    pattern = re.compile(rf"\b{re.escape(escaped_word)}(s|es|ed|d|ing)?\b", re.IGNORECASE)
    highlighted, count = pattern.subn(lambda m: f"<b>{m.group(0)}</b>", escaped_sent, count=1)
    if count > 0:
        return highlighted

    # Fallback for silent-e / y inflections (e.g., streamline -> streamlining, jeopardise -> jeopardising)
    if len(escaped_word) > 3 and escaped_word.lower().endswith("e"):
        stem = re.escape(escaped_word[:-1])
        pat_e = re.compile(rf"\b{stem}(?:ing|ed|er|es|e)\b", re.IGNORECASE)
        highlighted, count = pat_e.subn(lambda m: f"<b>{m.group(0)}</b>", escaped_sent, count=1)
        if count > 0:
            return highlighted
    return escaped_sent


def _resolve_stem_sentence(word: Dict[str, Any], pool_by_word: Dict[str, Dict[str, Any]]) -> str:
    ex = str(word.get("example_sentence") or "").strip()
    if ex and not _FORBIDDEN_META_RE.search(ex):
        return ex
    anchor_key = str(word.get("exam_anchor") or "").strip().lower()
    if anchor_key and anchor_key in pool_by_word:
        anchor_ex = str(pool_by_word[anchor_key].get("example_sentence") or "").strip()
        if anchor_ex and not _FORBIDDEN_META_RE.search(anchor_ex):
            return anchor_ex
    return ""


def _word_decks_and_sections(word: Dict[str, Any]) -> Tuple[Set[str], Set[Tuple[str, str]]]:
    decks: Set[str] = set()
    deck_secs: Set[Tuple[str, str]] = set()
    for ref in word.get("exam_refs") or []:
        if not isinstance(ref, dict):
            continue
        d = str(ref.get("deck") or "").strip()
        s = str(ref.get("section") or "").strip()
        if d:
            decks.add(d)
            if s:
                deck_secs.add((d, s))
    return decks, deck_secs


def _build_distractor_index(pool: List[Dict[str, Any]]) -> Dict[str, Any]:
    """Pre-index pool synonyms/antonyms by (deck, section), deck, pos_raw for O(1) lookup."""
    by_ds_pos: Dict[Tuple[str, str, str], List[str]] = {}
    by_ds: Dict[Tuple[str, str], List[str]] = {}
    by_deck_pos: Dict[Tuple[str, str], List[str]] = {}
    by_deck: Dict[str, List[str]] = {}
    by_pos: Dict[str, List[str]] = {}
    all_terms: List[str] = []
    pool_by_word: Dict[str, Dict[str, Any]] = {}

    bucket_seen: Dict[int, Set[str]] = {}

    def _add_unique(bucket: List[str], term: str) -> None:
        key = term.strip().lower()
        if not key:
            return
        seen = bucket_seen.setdefault(id(bucket), set())
        if key not in seen:
            seen.add(key)
            bucket.append(term)

    for w in pool:
        wl = str(w.get("word") or "").strip().lower()
        if wl and wl not in pool_by_word:
            pool_by_word[wl] = w

        pos_raw = str(w.get("pos_raw") or "").strip().lower()
        decks, deck_secs = _word_decks_and_sections(w)
        terms = [
            str(t).strip()
            for t in list(w.get("synonyms") or []) + list(w.get("antonyms") or [])
            if _is_clean_term(t)
        ]
        for t in terms:
            _add_unique(all_terms, t)
            if pos_raw:
                _add_unique(by_pos.setdefault(pos_raw, []), t)
            for d in decks:
                _add_unique(by_deck.setdefault(d, []), t)
                if pos_raw:
                    _add_unique(by_deck_pos.setdefault((d, pos_raw), []), t)
            for ds in deck_secs:
                _add_unique(by_ds.setdefault(ds, []), t)
                if pos_raw:
                    _add_unique(by_ds_pos.setdefault((ds[0], ds[1], pos_raw), []), t)

    return {
        "by_ds_pos": by_ds_pos,
        "by_ds": by_ds,
        "by_deck_pos": by_deck_pos,
        "by_deck": by_deck,
        "by_pos": by_pos,
        "all_terms": all_terms,
        "pool_by_word": pool_by_word,
    }


def _collect_tiered_distractors(
    word: Dict[str, Any],
    index: Dict[str, Any],
    forbidden_lower: Set[str],
    prefer_single: bool,
    priority_terms: Optional[List[str]] = None,
) -> Tuple[List[str], List[str]]:
    """
    Return (preferred_tiers_ordered, fallback_tiers_ordered) of deduplicated clean distractors
    excluding `forbidden_lower`.
    """
    pos_raw = str(word.get("pos_raw") or "").strip().lower()
    decks, deck_secs = _word_decks_and_sections(word)

    raw_tiers: List[List[str]] = []
    if priority_terms:
        raw_tiers.append(priority_terms)

    t1: List[str] = []
    t2: List[str] = []
    for ds in deck_secs:
        if pos_raw:
            t1.extend(index["by_ds_pos"].get((ds[0], ds[1], pos_raw), ()))
        t2.extend(index["by_ds"].get(ds, ()))
    raw_tiers.extend([t1, t2])

    t3: List[str] = []
    t4: List[str] = []
    for d in decks:
        if pos_raw:
            t3.extend(index["by_deck_pos"].get((d, pos_raw), ()))
        t4.extend(index["by_deck"].get(d, ()))
    raw_tiers.extend([t3, t4])

    if pos_raw:
        raw_tiers.append(index["by_pos"].get(pos_raw, []))
    raw_tiers.append(index["all_terms"])

    preferred: List[str] = []
    fallback: List[str] = []
    seen = set(forbidden_lower)

    for tier in raw_tiers:
        for term in tier:
            s = str(term or "").strip()
            if not s or not _is_clean_term(s):
                continue
            sl = s.lower()
            if sl in seen:
                continue
            seen.add(sl)
            if prefer_single:
                if _is_single_token(s):
                    preferred.append(s)
                else:
                    fallback.append(s)
            else:
                preferred.append(s)

    return preferred, fallback


def _pick_regular_distractors(
    chosen_base: List[str],
    needed: int,
    preferred: List[str],
    fallback: List[str],
    rng: random.Random,
) -> Optional[List[str]]:
    """Sample `needed` distractors that maintain uniqueness and len ratio <= 2.5."""
    chosen_low = {c.lower() for c in chosen_base}
    base_lens = [len(c) for c in chosen_base]
    base_min = min(base_lens)
    base_max = max(base_lens)

    def _compatible(cand_list: List[str]) -> List[str]:
        out = []
        for c in cand_list:
            if c.lower() in chosen_low:
                continue
            ln = len(c)
            if ln <= 0:
                continue
            new_min = min(base_min, ln)
            new_max = max(base_max, ln)
            if new_max / new_min <= 2.5:
                out.append(c)
        return out

    # Try preferred (single-token when target is single-token) first
    for source_list in (preferred, preferred + fallback):
        compat = _compatible(source_list)
        if len(compat) < needed:
            continue
        # Sample from front-weighted window to preserve tier priority while adding variety
        window_size = min(len(compat), max(needed * 5, 16))
        window = compat[:window_size]
        picked: List[str] = []
        picked_low = set(chosen_low)
        pool_copy = list(window)
        rng.shuffle(pool_copy)
        for cand in pool_copy:
            cl = cand.lower()
            if cl in picked_low:
                continue
            trial = chosen_base + picked + [cand]
            if _len_ratio_ok(trial):
                picked.append(cand)
                picked_low.add(cl)
                if len(picked) == needed:
                    return picked
        # If front window couldn't satisfy mutual ratio, try full compatible list
        if len(compat) > window_size:
            rest = list(compat)
            rng.shuffle(rest)
            picked = []
            picked_low = set(chosen_low)
            for cand in rest:
                cl = cand.lower()
                if cl in picked_low:
                    continue
                trial = chosen_base + picked + [cand]
                if _len_ratio_ok(trial):
                    picked.append(cand)
                    picked_low.add(cl)
                    if len(picked) == needed:
                        return picked

    return None


def build_trap_question(
    word: Dict[str, Any],
    mode: str,
    pool: List[Dict[str, Any]],
    rng: random.Random,
    _index: Optional[Dict[str, Any]] = None,
) -> Optional[Dict[str, Any]]:
    """
    Build a CLOSEST or OPPOSITE trap quiz question for `word`.
    Returns None if the target lacks a valid answer source or constraints cannot be met within 20 attempts.
    """
    if mode not in ("closest", "opposite"):
        return None

    target_word = str(word.get("word") or "").strip()
    if not target_word or not _is_clean_term(target_word):
        return None

    syns = [str(s).strip() for s in (word.get("synonyms") or []) if _is_clean_term(s)]
    ants = [str(a).strip() for a in (word.get("antonyms") or []) if _is_clean_term(a)]

    correct_src = syns if mode == "closest" else ants
    trap_src = ants if mode == "closest" else syns

    if not correct_src:
        return None

    index = _index if _index is not None else _build_distractor_index(pool)
    prefer_single = _is_single_token(target_word)

    forbidden_lower = (
        {s.lower() for s in syns}
        | {a.lower() for a in ants}
        | {target_word.lower()}
    )

    preferred_dist, fallback_dist = _collect_tiered_distractors(
        word=word,
        index=index,
        forbidden_lower=forbidden_lower,
        prefer_single=prefer_single,
    )

    # Prefer 1-token choices from correct_src / trap_src when target is 1-token
    def _order_by_token_pref(src_list: List[str]) -> Tuple[List[str], List[str]]:
        if not prefer_single:
            return list(src_list), []
        singles = [t for t in src_list if _is_single_token(t)]
        multis = [t for t in src_list if not _is_single_token(t)]
        return (singles, multis) if singles else (multis, [])

    corr_pref, corr_fb = _order_by_token_pref(correct_src)
    trap_pref, trap_fb = _order_by_token_pref(trap_src) if trap_src else ([], [])

    has_trap_source = len(trap_src) > 0

    for attempt in range(20):
        corr_pool = corr_pref if (attempt < 12 or not corr_fb) else (corr_pref + corr_fb)
        correct_opt = rng.choice(corr_pool)

        trap_opt: Optional[str] = None
        if has_trap_source:
            t_pool = trap_pref if (attempt < 12 or not trap_fb) else (trap_pref + trap_fb)
            valid_traps = [
                t for t in t_pool
                if t.lower() != correct_opt.lower() and _len_ratio_ok([correct_opt, t])
            ]
            if not valid_traps and trap_fb and attempt < 12:
                valid_traps = [
                    t for t in (trap_pref + trap_fb)
                    if t.lower() != correct_opt.lower() and _len_ratio_ok([correct_opt, t])
                ]
            if valid_traps:
                trap_opt = rng.choice(valid_traps)
            elif attempt < 12 and len(correct_src) > 1:
                continue

        base = [correct_opt, trap_opt] if trap_opt is not None else [correct_opt]
        needed = 4 - len(base)
        reg = _pick_regular_distractors(base, needed, preferred_dist, fallback_dist, rng)
        if reg is None:
            continue

        options = base + reg
        if len(options) != 4 or len({o.lower() for o in options}) != 4:
            continue
        if not _len_ratio_ok(options):
            continue

        rng.shuffle(options)
        answer_index = options.index(correct_opt)
        trap_index = options.index(trap_opt) if trap_opt is not None else -1

        sentence = _resolve_stem_sentence(word, index["pool_by_word"])
        stem_html = _format_stem_html(sentence, target_word)

        explain: Dict[str, Any] = {
            "synonyms": syns,
            "antonyms": ants,
            "meaning_vi": str(word.get("meaning_vi") or ""),
        }
        if trap_index == -1:
            explain["trap_unavailable"] = True

        return {
            "word_id": word.get("id"),
            "word": target_word,
            "pos": str(word.get("pos") or ""),
            "pos_raw": str(word.get("pos_raw") or ""),
            "mode": mode,
            "stem_html": stem_html,
            "options": options,
            "answer_index": answer_index,
            "trap_index": trap_index,
            "is_real_exam": False,
            "exam_label": "",
            "explain": explain,
        }

    return None


def build_real_exam_questions(
    pool: List[Dict[str, Any]],
    mode: str,
    rng: random.Random,
    _index: Optional[Dict[str, Any]] = None,
) -> List[Dict[str, Any]]:
    """
    Build real-exam questions for entries with exam_role in {'answer_syn', 'answer_ant'}
    whose exam_anchor exists in `pool`.
    """
    if mode not in ("closest", "opposite", "mixed"):
        return []

    index = _index if _index is not None else _build_distractor_index(pool)
    pool_by_word = index["pool_by_word"]

    # Pre-index distractor entries by (deck, question)
    distractors_by_dq: Dict[Tuple[str, str], List[str]] = {}
    for item in pool:
        if item.get("exam_role") != "distractor":
            continue
        w_text = str(item.get("word") or "").strip()
        if not _is_clean_term(w_text):
            continue
        for ref in item.get("exam_refs") or []:
            if not isinstance(ref, dict):
                continue
            d = str(ref.get("deck") or "").strip()
            for q in ref.get("questions") or []:
                distractors_by_dq.setdefault((d, str(q).upper()), []).append(w_text)

    real_questions: List[Dict[str, Any]] = []
    seen_real_keys: Set[Tuple[str, str, str]] = set()

    for ans_entry in pool:
        role = str(ans_entry.get("exam_role") or "").strip()
        if role not in ("answer_syn", "answer_ant"):
            continue
        q_mode = "closest" if role == "answer_syn" else "opposite"
        if mode != "mixed" and q_mode != mode:
            continue

        anchor_key = str(ans_entry.get("exam_anchor") or "").strip().lower()
        anchor_word = pool_by_word.get(anchor_key)
        if not anchor_word:
            continue

        correct_opt = str(ans_entry.get("word") or "").strip()
        target_word = str(anchor_word.get("word") or "").strip()
        if not _is_clean_term(correct_opt) or not _is_clean_term(target_word):
            continue

        # Determine deck & question number for exam_label across all ans_refs
        ans_refs = ans_entry.get("exam_refs") or []
        deck_code = ""
        first_deck = ""
        q_nums: List[str] = []
        dq_pairs: List[Tuple[str, str]] = []
        for ref in ans_refs:
            if not isinstance(ref, dict):
                continue
            ref_deck = str(ref.get("deck") or "").strip()
            if ref_deck and not first_deck:
                first_deck = ref_deck
            for q in ref.get("questions") or []:
                if not q:
                    continue
                q_up = str(q).upper()
                if q_up not in q_nums:
                    q_nums.append(q_up)
                if ref_deck:
                    dq_pairs.append((ref_deck, q_up))
                    if not deck_code:
                        deck_code = ref_deck
        if not deck_code:
            deck_code = first_deck
        if not q_nums:
            m_q = _Q_TOKEN_RE.search(str(ans_entry.get("exam_note") or ""))
            if m_q:
                q_nums = [f"Q{m_q.group(1)}"]
        if not deck_code:
            for a_ref in (anchor_word.get("exam_refs") or []):
                if isinstance(a_ref, dict):
                    ad = str(a_ref.get("deck") or "").strip()
                    if ad:
                        deck_code = ad
                        break

        q_tag = q_nums[0] if q_nums else ""
        dedupe_key = (anchor_key, correct_opt.lower(), q_mode)
        if dedupe_key in seen_real_keys:
            continue
        seen_real_keys.add(dedupe_key)

        syns = [str(s).strip() for s in (anchor_word.get("synonyms") or []) if _is_clean_term(s)]
        ants = [str(a).strip() for a in (anchor_word.get("antonyms") or []) if _is_clean_term(a)]
        trap_src = ants if q_mode == "closest" else syns

        forbidden_lower = (
            {s.lower() for s in syns}
            | {a.lower() for a in ants}
            | {target_word.lower(), correct_opt.lower()}
        )

        # Priority distractors from same (deck, Q)
        priority_terms: List[str] = []
        if dq_pairs:
            for d_item, q_item in dq_pairs:
                priority_terms.extend(distractors_by_dq.get((d_item, q_item), []))
        else:
            for q_item in q_nums:
                priority_terms.extend(distractors_by_dq.get((deck_code, q_item), []))

        prefer_single = _is_single_token(target_word)
        preferred_dist, fallback_dist = _collect_tiered_distractors(
            word=anchor_word,
            index=index,
            forbidden_lower=forbidden_lower,
            prefer_single=prefer_single,
            priority_terms=priority_terms,
        )

        valid_traps = [
            t for t in trap_src
            if t.lower() != correct_opt.lower() and _len_ratio_ok([correct_opt, t])
        ]
        if prefer_single:
            single_traps = [t for t in valid_traps if _is_single_token(t)]
            if single_traps:
                valid_traps = single_traps

        built = None
        for _ in range(20):
            trap_opt = rng.choice(valid_traps) if valid_traps else None
            base = [correct_opt, trap_opt] if trap_opt is not None else [correct_opt]
            needed = 4 - len(base)
            reg = _pick_regular_distractors(base, needed, preferred_dist, fallback_dist, rng)
            if reg is None:
                continue
            options = base + reg
            if len(options) != 4 or len({o.lower() for o in options}) != 4 or not _len_ratio_ok(options):
                continue
            rng.shuffle(options)
            answer_index = options.index(correct_opt)
            trap_index = options.index(trap_opt) if trap_opt is not None else -1

            sentence = _resolve_stem_sentence(anchor_word, pool_by_word)
            stem_html = _format_stem_html(sentence, target_word)

            label_parts = []
            if q_tag:
                label_parts.append(f"Câu thật {q_tag}")
            else:
                label_parts.append("Câu thật")
            if deck_code:
                label_parts.append(f"Đề {deck_code}")
            exam_label = " – ".join(label_parts)

            explain: Dict[str, Any] = {
                "synonyms": syns,
                "antonyms": ants,
                "meaning_vi": str(anchor_word.get("meaning_vi") or ""),
            }
            if trap_index == -1:
                explain["trap_unavailable"] = True

            built = {
                "word_id": anchor_word.get("id"),
                "word": target_word,
                "pos": str(anchor_word.get("pos") or ""),
                "pos_raw": str(anchor_word.get("pos_raw") or ""),
                "mode": q_mode,
                "stem_html": stem_html,
                "options": options,
                "answer_index": answer_index,
                "trap_index": trap_index,
                "is_real_exam": True,
                "exam_label": exam_label,
                "explain": explain,
            }
            break

        if built is not None:
            real_questions.append(built)

    return real_questions


def _matches_filters(word: Dict[str, Any], filters: Optional[Dict[str, Any]]) -> bool:
    if not filters:
        return True
    deck = filters.get("deck")
    section = filters.get("section")
    group = filters.get("group")
    cross_only = bool(filters.get("cross_only"))

    if deck or section:
        refs = word.get("exam_refs") or []
        matched_ref = False
        for ref in refs:
            if not isinstance(ref, dict):
                continue
            d_ok = (not deck) or (ref.get("deck") == deck)
            s_ok = (not section) or (ref.get("section") == section)
            if d_ok and s_ok:
                matched_ref = True
                break
        if not matched_ref:
            return False

    if group == "phrase9":
        if str(word.get("pos_raw") or "").lower() not in PHRASE_POS:
            return False

    if cross_only:
        if int(word.get("cross_exam_count") or 1) <= 1:
            return False

    return True


def select_trap_words(
    all_words: List[Dict[str, Any]],
    filters: Optional[Dict[str, Any]],
    count: int,
    now: str,
    rng: Optional[random.Random] = None,
) -> List[Dict[str, Any]]:
    """
    Filter and prioritize words for Trap Quiz:
      1. Due words (due_date <= now) first
      2. Higher lapses descending
      3. Random tie-break
    """
    r = rng if rng is not None else random.Random()
    filtered = [w for w in all_words if _matches_filters(w, filters)]
    keyed = []
    for w in filtered:
        due_str = str(w.get("due_date") or "")
        is_due = bool(due_str and now and due_str <= now)
        lapses = int(w.get("lapses") or 0)
        keyed.append((0 if is_due else 1, -lapses, r.random(), w))
    keyed.sort(key=lambda item: (item[0], item[1], item[2]))
    ordered = [item[3] for item in keyed]
    return ordered[:count] if count > 0 else ordered


def generate_trap_quiz_batch(
    pool: List[Dict[str, Any]],
    mode: str,
    count: int,
    now: str,
    filters: Optional[Dict[str, Any]] = None,
    rng: Optional[random.Random] = None,
) -> List[Dict[str, Any]]:
    """Generate up to `count` trap quiz questions (including real exam questions) efficiently."""
    r = rng if rng is not None else random.Random()
    if len(pool) < 4:
        return []

    index = _build_distractor_index(pool)
    questions: List[Dict[str, Any]] = []
    used_word_modes: Set[Tuple[Any, str]] = set()

    # Include real exam questions first (up to ~30% of batch or all if count allows)
    filtered_pool = [w for w in pool if _matches_filters(w, filters)] if filters else pool
    real_qs = build_real_exam_questions(filtered_pool, mode, r, _index=index)
    if filters:
        pool_by_word = index["pool_by_word"]
        real_qs = [
            rq for rq in real_qs
            if _matches_filters(pool_by_word.get(str(rq.get("word") or "").strip().lower(), {}), filters)
        ]
    r.shuffle(real_qs)
    max_real = max(1, count // 3) if real_qs else 0
    for rq in real_qs[:max_real]:
        questions.append(rq)
        rq_ident = rq.get("word_id") or (rq.get("word") or "").strip().lower()
        used_word_modes.add((rq_ident, rq["mode"]))
        if len(questions) >= count:
            return questions

    # Prioritize remaining candidates from pool
    prioritized = select_trap_words(filtered_pool, None, len(filtered_pool), now, rng=r)
    for w in prioritized:
        if len(questions) >= count:
            break
        if mode == "mixed":
            has_syn = bool(w.get("synonyms"))
            has_ant = bool(w.get("antonyms"))
            if has_syn and has_ant:
                m_order = ["closest", "opposite"]
                r.shuffle(m_order)
            elif has_syn:
                m_order = ["closest"]
            elif has_ant:
                m_order = ["opposite"]
            else:
                continue
        else:
            m_order = [mode]

        for chosen_mode in m_order:
            key = (w.get("id") or (w.get("word") or "").strip().lower(), chosen_mode)
            if key in used_word_modes:
                continue
            q = build_trap_question(w, chosen_mode, pool, r, _index=index)
            if q is not None:
                questions.append(q)
                used_word_modes.add(key)
                break

    return questions
