"""Official translations of passages that speakers read word for word (scripture, laws, classic texts...).

A reference file is plain UTF-8 text, one passage per line:

    REF|official translation
    2:255|...
    Article 12|...

REF is whatever identifies the passage. Numbered references such as 2:255 also match ranges
("39:1-3") and Persian/Arabic digits. The user keeps the file on their own computer and picks it in
Settings; the app never ships or downloads any reference text.
"""
from __future__ import annotations

import re
from pathlib import Path

_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")
_NUM_REF = re.compile(r"(\d+)\s*[:.]\s*(\d+)(?:\s*[-–—]\s*(?:(\d+)\s*[:.]\s*)?(\d+))?")


def _key(ref: str) -> str:
    return re.sub(r"\s+", " ", ref.translate(_DIGITS)).strip().lower()


class Reference:
    def __init__(self, path: str | Path | None):
        self.path = Path(path) if path else None
        self.items: dict[str, str] = {}
        if self.path and self.path.is_file():
            for line in self.path.read_text(encoding="utf-8-sig").splitlines():
                if "|" in line or "\t" in line:
                    ref, _, text = line.partition("|") if "|" in line else line.partition("\t")
                    if ref.strip() and text.strip():
                        self.items[_key(ref)] = text.strip()

    def __len__(self) -> int:
        return len(self.items)

    def lookup(self, ref: str) -> str:
        """Official text for a reference, or "" if the file does not have it."""
        if not ref or ref.strip() in ("", "?"):
            return ""
        k = _key(ref)
        if k in self.items:
            return self.items[k]
        m = _NUM_REF.search(k)
        if not m:
            return ""
        a, v1 = int(m.group(1)), int(m.group(2))
        if m.group(3) and int(m.group(3)) != a:
            return ""                       # ranges across chapters are not looked up
        v2 = int(m.group(4)) if m.group(4) else v1
        if v2 < v1 or v2 - v1 > 60:
            return ""
        parts = [self.items.get(f"{a}:{v}", "") for v in range(v1, v2 + 1)]
        return " ".join(parts) if all(parts) else ""


def spread(official: str, sources: list[str]) -> list[str]:
    """Splits an official text over several subtitle lines, in proportion to how much is said on each line,
    breaking only between words."""
    words = official.split()
    if not sources:
        return []
    if len(sources) == 1:
        return [" ".join(words)]
    weights = [max(1, len(s)) for s in sources]
    total = sum(weights)
    out, i, acc = [], 0, 0
    for k, w in enumerate(weights):
        acc += w
        if k == len(weights) - 1:
            end = len(words)
        else:
            end = max(i + 1, round(len(words) * acc / total)) if i < len(words) else i
            end = min(end, len(words) - (len(weights) - k - 1)) if len(words) >= len(weights) else min(end, len(words))
        out.append(" ".join(words[i:end]))
        i = end
    return out
