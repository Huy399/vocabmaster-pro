#!/usr/bin/env python3
"""Deterministic CSS bundler and minifier for VocabMaster Pro UIverse stylesheets."""
from pathlib import Path
import re
import sys

ROOT = Path(__file__).resolve().parent.parent
CSS_DIR = ROOT / "app" / "static" / "css"
OUTPUT_FILE = CSS_DIR / "uiverse-bundle.min.css"

SOURCE_FILES = [
    "uiverse-tokens-bg.css",
    "uiverse-buttons-toggles.css",
    "uiverse-cards.css",
    "uiverse-inputs-nav.css",
    "uiverse-feedback.css",
    "uiverse-tables-modals.css",
    "uiverse-animations.css",
]


def minify_css(css: str) -> str:
    """Safely minify CSS while preserving quoted strings and calc() operator spaces."""
    out = []
    i = 0
    n = len(css)

    # 1. Strip comments while preserving string literals verbatim
    tokens = []
    buf = []
    while i < n:
        ch = css[i]
        if ch in ('"', "'"):
            if buf:
                tokens.append(("code", "".join(buf)))
                buf = []
            quote = ch
            j = i + 1
            while j < n:
                if css[j] == "\\" and j + 1 < n:
                    j += 2
                    continue
                if css[j] == quote:
                    j += 1
                    break
                j += 1
            tokens.append(("str", css[i:j]))
            i = j
        elif ch == "/" and i + 1 < n and css[i + 1] == "*":
            end = css.find("*/", i + 2)
            if end == -1:
                break
            i = end + 2
        else:
            buf.append(ch)
            i += 1
    if buf:
        tokens.append(("code", "".join(buf)))

    # Replace strings with sentinel placeholders so regexes never touch them
    strings = []
    parts = []
    for kind, val in tokens:
        if kind == "str":
            idx = len(strings)
            strings.append(val)
            parts.append(f"__CSSSTR_{idx}__")
        else:
            parts.append(val)
    text = "".join(parts)

    # Protect calc(...) expressions so spaces around + and - stay intact
    calcs = []

    def _protect_calc(src: str) -> str:
        res = []
        pos = 0
        length = len(src)
        while pos < length:
            m = re.search(r"\bcalc\(", src[pos:])
            if not m:
                res.append(src[pos:])
                break
            start = pos + m.start()
            res.append(src[pos:start])
            depth = 0
            k = start + 4  # points to '('
            while k < length:
                if src[k] == "(":
                    depth += 1
                elif src[k] == ")":
                    depth -= 1
                    if depth == 0:
                        k += 1
                        break
                k += 1
            expr = re.sub(r"\s+", " ", src[start:k]).strip()
            expr = re.sub(r"\(\s+", "(", expr)
            expr = re.sub(r"\s+\)", ")", expr)
            idx = len(calcs)
            calcs.append(expr)
            res.append(f"__CSSCALC_{idx}__")
            pos = k
        return "".join(res)

    text = _protect_calc(text)

    # 2. Collapse whitespace & trim around punctuation
    text = re.sub(r"\s+", " ", text)
    text = re.sub(r"\s*([{}:;,>~])\s*", r"\1", text)
    # Restore space in `@media (...) and (...)` / `@supports ...` without touching CSS pseudo-classes (:not(...), etc.)
    text = re.sub(r"(?<![:\w-])and\(", "and (", text)
    text = re.sub(r"(?<![:\w-])or\(", "or (", text)
    text = re.sub(r"(?<![:\w-])not\(", "not (", text)
    # Remove redundant semicolons before closing brace
    text = re.sub(r";}", "}", text)
    text = text.strip()

    # 3. Restore calc() and string literals
    for idx, expr in enumerate(calcs):
        text = text.replace(f"__CSSCALC_{idx}__", expr)
    for idx, s in enumerate(strings):
        text = text.replace(f"__CSSSTR_{idx}__", s)

    return text


def main() -> int:
    chunks = []
    for name in SOURCE_FILES:
        path = CSS_DIR / name
        if not path.is_file():
            print(f"ERROR: Missing UIverse source CSS: {path}", file=sys.stderr)
            return 1
        chunks.append(path.read_text(encoding="utf-8"))

    combined = "\n".join(chunks)
    minified = minify_css(combined)

    # Verify zero duplicate @keyframes in output
    kf_names = re.findall(r"@keyframes\s+([A-Za-z0-9_-]+)", minified)
    dups = sorted({k for k in kf_names if kf_names.count(k) > 1})
    if dups:
        print(f"ERROR: Duplicate @keyframes in bundle: {dups}", file=sys.stderr)
        return 1

    # Verify no CSS pseudo-class got corrupted with a space before '(' (e.g. ':not (')
    bad_pseudo = re.findall(r":[a-z-]+\s+\(", minified)
    if ":not (" in minified or bad_pseudo:
        print(f"ERROR: Corrupted CSS pseudo-class spacing in bundle: {bad_pseudo[:5]}", file=sys.stderr)
        return 1

    OUTPUT_FILE.write_text(minified, encoding="utf-8")
    print(f"Built {OUTPUT_FILE.relative_to(ROOT)} ({len(minified):,} bytes, {len(kf_names)} unique @keyframes)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
