"""Per-language translation rules: shipped defaults, copied to the data folder for the user to edit."""
from pathlib import Path

from .. import paths


def rules_file(lang: str) -> Path:
    d = paths.sub("rules")
    f = d / f"{lang}.txt"
    if not f.exists():
        src = paths.resource("rules", f"{lang}.txt")
        if not src.exists():
            src = paths.resource("rules", "_default.txt")
        f.write_text(src.read_text(encoding="utf-8"), encoding="utf-8")
    return f


def load_rules(lang: str) -> list[str]:
    lines = rules_file(lang).read_text(encoding="utf-8").splitlines()
    return [l.strip() for l in lines if l.strip() and not l.strip().startswith("#")]
