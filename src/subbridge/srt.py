"""SRT reading/writing and subtitle-sized cue building."""
from __future__ import annotations

import re
from dataclasses import dataclass, field
from pathlib import Path


@dataclass
class Cue:
    start: float
    end: float
    text: str


@dataclass
class Word:
    start: float
    end: float
    word: str


@dataclass
class Segment:
    start: float
    end: float
    text: str
    words: list[Word] = field(default_factory=list)


def fmt_ts(sec: float) -> str:
    ms = max(0, int(round(sec * 1000)))
    h, ms = divmod(ms, 3_600_000)
    m, ms = divmod(ms, 60_000)
    s, ms = divmod(ms, 1000)
    return f"{h:02}:{m:02}:{s:02},{ms:03}"


def parse_ts(ts: str) -> float:
    ts = ts.strip().replace(".", ",")
    hms, _, ms = ts.partition(",")
    parts = [int(p) for p in hms.split(":")]
    while len(parts) < 3:
        parts.insert(0, 0)
    h, m, s = parts
    return h * 3600 + m * 60 + s + int((ms or "0").ljust(3, "0")[:3]) / 1000


_TS = re.compile(r"(\d+:\d{2}:\d{2}[,.]\d{1,3}|\d{2}:\d{2}[,.]\d{1,3})\s*-->\s*(\d+:\d{2}:\d{2}[,.]\d{1,3}|\d{2}:\d{2}[,.]\d{1,3})")
_TAG = re.compile(r"<[^>]+>|\{\\[^}]*\}")


def parse_srt(text: str) -> list[Cue]:
    """Parses SRT (and plain WebVTT cue bodies); tolerant of BOMs, CRLF and missing indexes."""
    text = text.lstrip("﻿").replace("\r\n", "\n").replace("\r", "\n")
    cues: list[Cue] = []
    for block in re.split(r"\n\s*\n", text.strip()):
        lines = [l for l in block.split("\n")]
        for i, line in enumerate(lines):
            m = _TS.search(line)
            if m:
                body = "\n".join(_TAG.sub("", l).strip() for l in lines[i + 1:]).strip()
                cues.append(Cue(parse_ts(m.group(1)), parse_ts(m.group(2)), body))
                break
    return cues


def read_srt(path: str | Path) -> list[Cue]:
    return parse_srt(Path(path).read_text(encoding="utf-8-sig", errors="replace"))


def format_srt(cues: list[Cue]) -> str:
    return "\n\n".join(f"{i}\n{fmt_ts(c.start)} --> {fmt_ts(c.end)}\n{c.text.strip()}" for i, c in enumerate(cues, 1)) + "\n"


def write_srt(path: str | Path, cues: list[Cue], bom: bool = False) -> None:
    Path(path).write_text(format_srt(cues), encoding="utf-8-sig" if bom else "utf-8")


def cues_from_segments(segments: list[Segment], max_chars: int = 84, max_dur: float = 6.0,
                       min_sentence: int = 25, max_gap: float = 0.8) -> list[Cue]:
    """Cuts recognizer segments into subtitle-sized cues at word boundaries.
    A cue ends at: the character/duration limit, a sentence end, or a pause in speech."""
    out: list[Cue] = []
    for seg in segments:
        if not seg.words:
            out.extend(split_long_cue(Cue(seg.start, seg.end, seg.text.strip()), max_chars))
            continue
        cur, start, last_end = "", None, None
        for w in seg.words:
            if start is not None and last_end is not None and w.start - last_end > max_gap and cur.strip():
                out.append(Cue(start, last_end, cur.strip()))
                cur, start = "", None
            if start is None:
                start = w.start
            cur += w.word
            last_end = w.end
            t = cur.strip()
            if len(t) >= max_chars or (w.end - start) >= max_dur or (t.endswith((".", "?", "!")) and len(t) >= min_sentence):
                out.append(Cue(start, w.end, t))
                cur, start = "", None
        if cur.strip() and start is not None:
            out.append(Cue(start, last_end, cur.strip()))
    return [c for c in out if c.text]


def split_long_cue(cue: Cue, max_chars: int = 90) -> list[Cue]:
    """Fallback when no word timings exist: split at sentence/comma boundaries, time shared by length."""
    text = re.sub(r"\s+", " ", cue.text).strip()
    if len(text) <= max_chars:
        return [Cue(cue.start, cue.end, text)] if text else []
    chunks: list[str] = []
    for s in re.split(r"(?<=[.?!])\s+", text):
        while len(s) > max_chars:
            cut = max(s.rfind(", ", 0, max_chars), s.rfind(" ", 0, max_chars))
            cut = cut if cut > 30 else max_chars
            chunks.append(s[:cut + 1].strip())
            s = s[cut + 1:].strip()
        if chunks and len(chunks[-1]) + len(s) + 1 <= max_chars * 0.6:
            chunks[-1] += " " + s
        elif s:
            chunks.append(s)
    total = sum(len(c) for c in chunks) or 1
    t, out = cue.start, []
    for c in chunks:
        d = (cue.end - cue.start) * len(c) / total
        out.append(Cue(t, t + d, c))
        t += d
    return out


def normalize(cues: list[Cue], max_chars: int = 90) -> list[Cue]:
    out: list[Cue] = []
    for c in cues:
        out.extend(split_long_cue(c, max_chars))
    return out
