"""Step 1 of a job: tools -> video -> source subtitles (existing ones, or speech recognition)."""
from __future__ import annotations

import threading
from pathlib import Path

from .job import Job
from .settings import Settings
from .source import extract_audio, fetch, is_url, read_info
from .srt import write_srt
from .tools import Tools
from .transcribe import Transcriber
from .util import Log, Progress


def prepare(source: str, name: str, settings: Settings, log: Log, progress: Progress,
            cancel: threading.Event | None = None, tools: Tools | None = None) -> Job:
    tools = tools or Tools(log, progress)
    url = is_url(source)
    log(f"Machine: {tools.hw.describe()}")
    progress(-1, "checking tools")
    tools.ensure(need_download=url)

    info = read_info(tools, source)
    job = Job.create(settings.jobs_path(), name or info["title"], source)
    job.title, job.duration = info["title"], info["duration"]
    job.spoken_lang = settings.spoken_lang or job.spoken_lang
    job.target_lang = settings.target_lang
    job.save()
    log(f"Job folder: {job.path}")

    if job.source_srt.exists() and job.state not in ("new",):
        log("Source subtitles already exist - skipping to translation")
        return job

    found = fetch(job, tools, log, progress, job.spoken_lang)
    if found:
        job.set_state("transcribed")
        job.note(f"source: {job.subs_origin}")
        return job

    if cancel and cancel.is_set():
        return job
    log("No existing subtitles - recognizing speech")
    wav = extract_audio(job, tools, settings.audio_cleanup)
    try:
        tr = Transcriber(tools, settings.whisper_model, log, progress, cancel)
        cues, lang, secs = tr.run(wav, job.spoken_lang)
    finally:
        Path(wav).unlink(missing_ok=True)
    write_srt(job.source_srt, cues)
    job.spoken_lang = lang
    job.subs_origin = f"{tr.used}, {secs / 60:.1f} min"
    job.set_state("transcribed")
    job.note(f"source: {job.subs_origin}; {len(cues)} lines")
    log(f"Done: {len(cues)} subtitle lines in {secs / 60:.1f} min")
    return job
