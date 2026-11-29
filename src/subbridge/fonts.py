"""Finding the right font file for burned-in subtitles, and checking it before a long burn.

Windows often has several files for one family (a variable font with every weight in one file, and static
files per weight). The subtitle renderer (libass) shapes Persian/Arabic correctly with static files but can
show empty squares with some variable fonts, so a static file is preferred. Vazirmatn Medium is built in.
"""
from __future__ import annotations

import os
import re
import sys
import unicodedata
from pathlib import Path

from . import paths


def _norm(s: str) -> str:
    return re.sub(r"[\s_-]+", "", s or "").lower()


def bundled_fonts() -> list[Path]:
    d = paths.resource("fonts")
    return sorted(p for p in Path(d).glob("*") if p.suffix.lower() in (".ttf", ".otf")) if Path(d).exists() else []


def _names(path: Path) -> tuple[set[str], bool]:
    """Normalised names a font file answers to, and whether it is a variable font."""
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(str(path), lazy=True, fontNumber=0)
        nm = f["name"]
        get = lambda i: (nm.getDebugName(i) or "")  # noqa: E731
        fam, sub, tfam, tsub, full = get(1), get(2), get(16), get(17), get(4)
        names = {_norm(fam), _norm(full), _norm(fam + sub), _norm(tfam + tsub), _norm(tfam)}
        if _norm(sub) == "regular":
            names.add(_norm(fam))
        variable = "fvar" in f
        f.close()
        return {n for n in names if n}, variable
    except Exception:
        return {_norm(path.stem)}, "[" in path.stem or "vf" in path.stem.lower()


def _system_candidates(family: str) -> list[Path]:
    first = _norm(family.split()[0]) if family.split() else ""
    out: list[Path] = []
    if sys.platform == "win32":
        import winreg
        for root, key in ((winreg.HKEY_CURRENT_USER, r"Software\Microsoft\Windows NT\CurrentVersion\Fonts"),
                          (winreg.HKEY_LOCAL_MACHINE, r"SOFTWARE\Microsoft\Windows NT\CurrentVersion\Fonts")):
            try:
                with winreg.OpenKey(root, key) as k:
                    i = 0
                    while True:
                        try:
                            n, v, _ = winreg.EnumValue(k, i)
                        except OSError:
                            break
                        i += 1
                        if not _norm(n).startswith(first) and not _norm(Path(str(v)).stem).startswith(first):
                            continue
                        p = Path(v) if os.path.isabs(v) else Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / v
                        if p.exists():
                            out.append(p)
            except OSError:
                pass
        user = Path(os.environ.get("LOCALAPPDATA", "")) / "Microsoft/Windows/Fonts"
        if user.exists():
            out += [p for p in user.glob("*") if _norm(p.stem).startswith(first)]
    else:
        for d in (Path.home() / "Library/Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts"),
                  Path.home() / ".fonts", Path.home() / ".local/share/fonts", Path("/usr/share/fonts")):
            if d.exists():
                out += [f for f in d.rglob("*") if f.suffix.lower() in (".ttf", ".otf") and _norm(f.stem).startswith(first)]
    seen, uniq = set(), []
    for p in out:
        k = str(p).lower()
        if k not in seen and p.suffix.lower() in (".ttf", ".otf", ".ttc"):
            seen.add(k)
            uniq.append(p)
    return uniq


def find_font_file(family: str) -> Path | None:
    """Best file for a font family name as shown in Settings: built-in fonts first, then installed static
    files, then installed variable files."""
    want = _norm(family)
    if not want:
        return None
    for p in bundled_fonts():
        if want in _names(p)[0]:
            return p
    static, variable = [], []
    for p in _system_candidates(family):
        names, var = _names(p)
        if want in names:
            (variable if var else static).append(p)
    return (static or variable or [None])[0]


def is_variable(path: Path) -> bool:
    return _names(path)[1]


def missing_chars(path: Path, text: str) -> list[str]:
    """Visible characters of the text that the font has no glyph for."""
    try:
        from fontTools.ttLib import TTFont
        f = TTFont(str(path), lazy=True, fontNumber=0)
        cmap = f.getBestCmap() or {}
        f.close()
    except Exception:
        return []
    out = []
    for ch in sorted(set(text)):
        if ch.isspace() or unicodedata.category(ch) in ("Cf", "Cc", "Mn") or ord(ch) in cmap:
            continue
        out.append(ch)
    return out


def check(family: str, text: str) -> list[str]:
    """Problems to tell the user about before burning (empty list = fine)."""
    p = find_font_file(family)
    if not p:
        return [f"font_not_found:{family}"]
    probs = []
    if is_variable(p):
        probs.append(f"font_variable:{family}")
    miss = missing_chars(p, text)
    if miss:
        probs.append(f"font_missing:{family}:{' '.join(miss[:20])}")
    return probs
