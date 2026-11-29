"""Getting the video and any subtitles it already has (YouTube human-made subs or a text track in the file)."""
from __future__ import annotations

import json
import re
import shutil
from pathlib import Path

from .job import Job
from .srt import normalize, read_srt, write_srt
from .tools import Tools
from .util import Log, Progress, popen, run_quiet

TEXT_SUB_CODECS = {"subrip", "ass", "ssa", "mov_text", "webvtt", "text"}


def is_url(s: str) -> bool:
    return bool(re.match(r"^https?://", s.strip(), re.I))


def probe(tools: Tools, path: Path) -> dict:
    out = run_quiet([tools.ffprobe(), "-v", "error", "-show_entries",
                     "format=duration:stream=index,codec_type,codec_name:stream_tags=language",
                     "-of", "json", path], timeout=120).stdout
    return json.loads(out or "{}")


def read_info(tools: Tools, src: str) -> dict:
    """Title and duration, before anything is downloaded."""
    if is_url(src):
        cmd = [tools.ytdlp(), "--no-playlist", "--skip-download", "--dump-single-json", "--no-warnings", src]
        r = run_quiet(cmd, timeout=180, env=tools.env())
        if r.returncode != 0 and tools.update_ytdlp():      # YouTube changed something: newer yt-dlp, one retry
            r = run_quiet(cmd, timeout=180, env=tools.env())
        if r.returncode != 0:
            lines = (r.stdout + r.stderr).strip().splitlines()
            raise RuntimeError("could not read the link" + (": " + lines[-1] if lines else ""))
        d = json.loads(r.stdout)
        return {"title": d.get("title") or d.get("id"), "duration": float(d.get("duration") or 0), "id": d.get("id")}
    p = Path(src)
    if not p.is_file():
        raise RuntimeError(f"file not found: {src}")
    info = probe(tools, p)
    return {"title": p.stem, "duration": float(info.get("format", {}).get("duration") or 0), "id": str(p)}


def fetch(job: Job, tools: Tools, log: Log, progress: Progress, spoken_lang: str = "") -> bool:
    """Puts the video in the job folder and, when possible, source.srt from existing subtitles.
    Returns True if subtitles were found (so speech recognition is not needed)."""
    log = log or (lambda s: None)
    if is_url(job.source):
        _download(job, tools, log, progress)
        found = _youtube_subs(job, tools, log, spoken_lang)
    else:
        src = Path(job.source)
        ext = src.suffix.lower() or ".mp4"
        job.video = f"{job.name}{ext}"
        if not job.video_path.exists():
            log(f"Copying {src.name} into the job folder (the original stays where it is)")
            shutil.copy2(src, job.video_path)
        found = _embedded_subs(job, tools, log, spoken_lang)
    job.set_state("fetched")
    return found


def _download(job: Job, tools: Tools, log: Log, progress: Progress) -> None:
    job.video = f"{job.name}.mp4"
    if job.video_path.exists():
        log("Video already downloaded")
        return
    log("Downloading video ...")
    tmpl = str(job.path / "download.%(ext)s")
    cmd = [tools.ytdlp(), "--no-playlist", "--newline", "-f", "bv*[height<=1080]+ba/b", "--merge-output-format", "mp4",
           "--ffmpeg-location", str(Path(tools.ffmpeg()).parent), "-o", tmpl, job.source]
    p = popen(cmd, env=tools.env())
    pct = re.compile(r"\[download\]\s+([\d.]+)%")
    tail = []
    for line in p.stdout:
        line = line.rstrip()
        tail = (tail + [line])[-15:]
        m = pct.search(line)
        if m and progress:
            progress(float(m.group(1)) / 100, "download " + line.split("of", 1)[-1].strip()[:40])
    p.wait()
    got = job.path / "download.mp4"
    if p.returncode != 0 or not got.exists():
        raise RuntimeError("download failed:\n" + "\n".join(tail[-6:]))
    got.replace(job.video_path)
    log("Download complete")


def _pick(langs: list[str], spoken: str) -> str | None:
    if not langs:
        return None
    pref = [spoken] if spoken else []
    pref += ["en"]
    for p in pref:
        for l in langs:
            if l.lower().startswith(p.lower()):
                return l
    return langs[0]


def _youtube_subs(job: Job, tools: Tools, log: Log, spoken: str) -> bool:
    log("Looking for the video's own (human-made) subtitles ...")
    r = run_quiet([tools.ytdlp(), "--no-playlist", "--skip-download", "--write-subs", "--no-write-auto-subs",
                   "--sub-langs", "all,-live_chat", "--convert-subs", "srt",
                   "--ffmpeg-location", str(Path(tools.ffmpeg()).parent),
                   "-o", str(job.path / "subs"), job.source], timeout=300, env=tools.env())
    files = sorted(job.path.glob("subs.*.srt"))
    langs = [f.name[5:-4] for f in files]
    lang = _pick(langs, spoken)
    if lang:
        cues = normalize(read_srt(job.path / f"subs.{lang}.srt"))
        write_srt(job.source_srt, cues)
        job.subs_origin = f"youtube-subs:{lang} (available: {', '.join(langs)})"
        job.spoken_lang = job.spoken_lang or lang.split("-")[0]
        log(f"Found subtitles ({', '.join(langs)}) - using '{lang}', no speech recognition needed")
    for f in files:
        try:
            f.unlink(missing_ok=True)
        except OSError as e:
            log(f"could not remove {f.name}: {e}")
    return bool(lang)


def _embedded_subs(job: Job, tools: Tools, log: Log, spoken: str) -> bool:
    log("Looking for a subtitle track inside the file ...")
    info = probe(tools, job.video_path)
    job.duration = float(info.get("format", {}).get("duration") or job.duration or 0)
    tracks = [s for s in info.get("streams", []) if s.get("codec_type") == "subtitle" and s.get("codec_name") in TEXT_SUB_CODECS]
    if not tracks:
        return False
    langs = [(s.get("tags", {}) or {}).get("language", "und") for s in tracks]
    want = {"en": "en", "": "en"}.get(spoken, spoken)
    idx = next((i for i, l in enumerate(langs) if l.lower().startswith(want[:2])), 0)
    tmp = job.path / "_embedded.srt"
    run_quiet([tools.ffmpeg(), "-y", "-v", "error", "-i", job.video_path, "-map", f"0:{tracks[idx]['index']}", tmp], timeout=300)
    cues = normalize(read_srt(tmp)) if tmp.exists() else []
    tmp.unlink(missing_ok=True)
    if not cues:
        return False
    write_srt(job.source_srt, cues)
    job.subs_origin = f"embedded:{langs[idx]}"
    log(f"Found a subtitle track in the file (language '{langs[idx]}') - no speech recognition needed")
    return True


def extract_audio(job: Job, tools: Tools, cleanup: str = "light") -> Path:
    filters = {
        "off": [],
        "light": ["highpass=f=80", "lowpass=f=7500", "loudnorm"],
        "strong": ["highpass=f=80", "lowpass=f=7500", "afftdn=nf=-25", "loudnorm"],   # old tapes (VHS) and noisy rooms
    }.get(cleanup, [])
    wav = job.path / "_audio.wav"
    cmd = [tools.ffmpeg(), "-y", "-nostdin", "-v", "error", "-i", job.video_path, "-vn", "-ac", "1", "-ar", "16000"]
    if filters:
        cmd += ["-af", ",".join(filters)]
    r = run_quiet(cmd + [wav], timeout=3600)
    if not wav.exists():
        raise RuntimeError("audio extraction failed: " + r.stdout[-400:])
    return wav
