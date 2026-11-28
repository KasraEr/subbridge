"""Runs a translation: in batches through an API, or as copy/paste parts for a chat window."""
from __future__ import annotations

import threading

from ..job import Job, Quote
from ..settings import Settings
from ..srt import Cue, read_srt, write_srt
from ..util import Log, Progress
from . import api
from .prompt import QUOTE_RE, manual_prompt, parse_lines, quote_prompt, system_prompt, user_prompt
from .rules import load_rules

CONTEXT = 4           # already-translated lines sent along for continuity
MANUAL_LINES = 350    # lines per manual part (fits comfortably in a chat message)


class Translator:
    def __init__(self, job: Job, settings: Settings, log: Log = None, progress: Progress = None,
                 cancel: threading.Event | None = None):
        self.job = job
        self.s = settings
        self.log = log or (lambda s: None)
        self.progress = progress or (lambda f, s: None)
        self.cancel = cancel or threading.Event()
        self.cues: list[Cue] = read_srt(job.source_srt)
        self.rules = load_rules(job.target_lang)
        self.system = system_prompt(job.target_lang, self.rules, settings.protect_quotes)

    # ------------------------------------------------------------------ helpers
    @property
    def done(self) -> dict[int, str]:
        return {int(k): v for k, v in self.job.translations.items()}

    def missing(self) -> list[int]:
        d = self.done
        return [i for i in range(1, len(self.cues) + 1) if not d.get(i)]

    def _context(self, first: int) -> list[tuple[int, str, str]]:
        d = self.done
        return [(n, self.cues[n - 1].text, d[n]) for n in range(max(1, first - CONTEXT), first) if n in d]

    def _store(self, got: dict[int, str]) -> int:
        n_ok = 0
        for n, t in got.items():
            if 1 <= n <= len(self.cues) and t:
                self.job.translations[str(n)] = t
                n_ok += 1
        self.job.save()
        return n_ok

    # ------------------------------------------------------------------ API mode
    def run_api(self) -> None:
        key = self.s.get_api_key()
        if not key and self.s.provider == "anthropic":
            raise api.ApiError("no API key set (Settings)")
        self.job.set_state("translating")
        size = max(20, int(self.s.batch_lines))
        rounds = 0
        while self.missing() and rounds < 3:
            todo = self.missing()
            batches = [todo[i:i + size] for i in range(0, len(todo), size)]
            for bi, batch in enumerate(batches, 1):
                if self.cancel.is_set():
                    return
                self.progress((len(self.cues) - len(self.missing())) / len(self.cues),
                              f"translating lines {batch[0]}-{batch[-1]} of {len(self.cues)}")
                items = [(n, self.cues[n - 1].text) for n in batch]
                text = api.complete(self.s.provider, key, self.s.api_model,
                                    self.system, user_prompt(items, self._context(batch[0]), self.job.title),
                                    base=self.s.api_base)
                got = {n: t for n, t in parse_lines(text).items() if n in set(batch)}
                self.log(f"batch {bi}/{len(batches)}: {len(got)}/{len(batch)} lines")
                self._store(got)
            rounds += 1
        if self.missing():
            raise RuntimeError(f"{len(self.missing())} lines are still untranslated: {self.missing()[:10]} ...")
        self.after_translation()

    # ------------------------------------------------------------------ manual mode
    def manual_parts(self) -> list[str]:
        todo = self.missing() or list(range(1, len(self.cues) + 1))
        chunks = [todo[i:i + MANUAL_LINES] for i in range(0, len(todo), MANUAL_LINES)]
        out = []
        for i, ch in enumerate(chunks, 1):
            items = [(n, self.cues[n - 1].text) for n in ch]
            out.append(manual_prompt(self.system, user_prompt(items, self._context(ch[0]), self.job.title), i, len(chunks)))
        return out

    def import_manual(self, text: str) -> tuple[int, list[int]]:
        """Stores pasted lines; returns (lines stored, still missing)."""
        if self.job.state in ("new", "fetched", "transcribed"):
            self.job.set_state("translating")
        n = self._store(parse_lines(text))
        miss = self.missing()
        if not miss:
            self.after_translation()
        return n, miss

    # ------------------------------------------------------------------ quoted passages
    def after_translation(self) -> None:
        quotes = self.find_quotes()
        self.job.quotes = [q.__dict__ for q in quotes]
        if quotes:
            self.job.set_state("quotes")
            self.log(f"{len(quotes)} quoted passage(s) need an official translation")
        else:
            self.finish()

    def find_quotes(self) -> list[Quote]:
        d = self.done
        quotes: list[Quote] = []
        for n in range(1, len(self.cues) + 1):
            for ref in QUOTE_RE.findall(d.get(n, "")):
                ref = ref.strip() or "?"
                q = next((q for q in quotes if q.ref == ref and q.lines and n - q.lines[-1] <= 3), None)
                if q:
                    if n not in q.lines:
                        q.lines.append(n)
                        q.source += " " + self.cues[n - 1].text
                else:
                    quotes.append(Quote(ref=ref, lines=[n], source=self.cues[n - 1].text))
        # keep the official texts the user already typed
        old = {(q["ref"], tuple(q["lines"])): q.get("official", "") for q in self.job.quotes}
        for q in quotes:
            q.official = old.get((q.ref, tuple(q.lines)), "")
        return quotes

    def quote_prompts(self) -> list[tuple[int, str]]:
        """(index, prompt) for every passage that has an official translation but still has markers."""
        d = self.done
        out = []
        for i, q in enumerate(self.job.quote_objs()):
            if not q.official.strip():
                continue
            if not any(QUOTE_RE.search(d.get(n, "")) for n in q.lines):
                continue
            lines = [(n, self.cues[n - 1].text, d.get(n, "")) for n in q.lines]
            out.append((i, quote_prompt(self.job.target_lang, self.rules, q.ref, q.official, lines)))
        return out

    def fill_quotes_api(self) -> None:
        key = self.s.get_api_key()
        for i, p in self.quote_prompts():
            q = self.job.quote_objs()[i]
            text = api.complete(self.s.provider, key, self.s.api_model, "You place official translations of quoted passages into subtitles.",
                                p, base=self.s.api_base)
            self._store({n: t for n, t in parse_lines(text).items() if n in q.lines})
        self.check_quotes_done()

    def import_quote_answer(self, text: str) -> None:
        allowed = {n for q in self.job.quote_objs() for n in q.lines}
        self._store({n: t for n, t in parse_lines(text).items() if n in allowed})
        self.check_quotes_done()

    def leave_quotes_as_is(self) -> None:
        """Leaves the remaining marked passages without an official text (user's choice)."""
        for n, t in self.done.items():
            if QUOTE_RE.search(t):
                self.job.translations[str(n)] = QUOTE_RE.sub("…", t)
        self.finish()

    def check_quotes_done(self) -> None:
        if not any(QUOTE_RE.search(t) for t in self.done.values()):
            self.finish()
        else:
            self.job.save()

    # ------------------------------------------------------------------ output
    def finish(self) -> None:
        d = self.done
        out = [Cue(c.start, c.end, d.get(i, c.text)) for i, c in enumerate(self.cues, 1)]
        write_srt(self.job.target_srt, out, bom=True)
        self.job.set_state("translated")
        self.log(f"Subtitles written: {self.job.target_srt.name}")
