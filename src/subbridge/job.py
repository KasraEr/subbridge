"""A job = one video in its own folder: <name>/<name>.<ext>, source.srt, <name>.<lang>.srt, job.json."""
from __future__ import annotations

import json
import time
from dataclasses import asdict, dataclass, field
from pathlib import Path

from .util import safe_name

STATES = ["new", "fetched", "transcribed", "translating", "quotes", "translated", "done"]


@dataclass
class Quote:
    ref: str                     # e.g. "3:59-63" or "?" if unknown
    lines: list[int]             # cue numbers (1-based) that hold the quote
    source: str                  # original-language text
    official: str = ""           # official translation supplied by the user


@dataclass
class Job:
    folder: str
    name: str
    source: str                  # URL or original file path
    title: str = ""
    duration: float = 0.0
    video: str = ""              # file name inside the folder
    spoken_lang: str = ""
    target_lang: str = "fa"
    subs_origin: str = ""        # "youtube-subs:en", "embedded:eng", "whisper:large-v3 cuda/float16 ..."
    state: str = "new"
    translations: dict = field(default_factory=dict)   # "n" -> text
    quotes: list = field(default_factory=list)         # list[Quote as dict]
    log: list = field(default_factory=list)
    created: float = field(default_factory=time.time)

    # ------------------------------------------------------------------ files
    @property
    def path(self) -> Path:
        return Path(self.folder)

    @property
    def video_path(self) -> Path:
        return self.path / self.video

    @property
    def source_srt(self) -> Path:
        return self.path / "source.srt"

    @property
    def target_srt(self) -> Path:
        return self.path / f"{self.name}.srt"

    def out_video(self, hard: bool = False) -> Path:
        ext = Path(self.video).suffix.lower()
        if hard:
            return self.path / f"{self.name} (hard).mp4"
        return self.path / f"{self.name} (subtitled){ext if ext in ('.mp4', '.mkv') else '.mkv'}"

    # ------------------------------------------------------------------ persistence
    def save(self) -> None:
        (self.path / "job.json").write_text(json.dumps(asdict(self), ensure_ascii=False, indent=1), encoding="utf-8")

    def note(self, msg: str) -> None:
        self.log.append(f"{time.strftime('%Y-%m-%d %H:%M')}  {msg}")
        self.save()

    def set_state(self, state: str) -> None:
        self.state = state
        self.save()

    def quote_objs(self) -> list[Quote]:
        return [Quote(**q) for q in self.quotes]

    @classmethod
    def load(cls, folder: str | Path) -> "Job":
        d = json.loads((Path(folder) / "job.json").read_text(encoding="utf-8"))
        d["folder"] = str(folder)
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})

    @classmethod
    def create(cls, jobs_dir: Path, name: str, source: str) -> "Job":
        base = safe_name(name)
        folder = jobs_dir / base
        n = 2
        while folder.exists() and (folder / "job.json").exists():
            try:
                if cls.load(folder).source == source:
                    return cls.load(folder)          # same input again: resume the existing job
            except Exception:
                pass
            folder = jobs_dir / f"{base} ({n})"
            n += 1
        folder.mkdir(parents=True, exist_ok=True)
        job = cls(folder=str(folder), name=folder.name, source=source)
        job.save()
        return job


def list_jobs(jobs_dir: Path) -> list[Job]:
    out = []
    for f in sorted(jobs_dir.glob("*/job.json"), key=lambda p: p.stat().st_mtime, reverse=True):
        try:
            out.append(Job.load(f.parent))
        except Exception:
            pass
    return out
