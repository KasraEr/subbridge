"""Final videos: subtitles as a selectable track, or burned into the picture."""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

from .job import Job
from .settings import HardsubStyle
from .tools import Tools
from .translate.languages import iso3, name
from .util import Progress, popen, run_quiet


def soft(job: Job, tools: Tools) -> Path:
    out = job.out_video(hard=False)
    ext = out.suffix
    codec = "mov_text" if ext == ".mp4" else "srt"
    tmp = out.with_name("_tmp" + ext)
    cmd = [tools.ffmpeg(), "-y", "-v", "error", "-i", job.video_path, "-sub_charenc", "UTF-8", "-i", job.target_srt,
           "-map", "0:v?", "-map", "0:a?", "-map", "1:0", "-c", "copy", "-c:s", codec,
           "-metadata:s:s:0", f"language={iso3(job.target_lang)}", "-metadata:s:s:0", f"title={name(job.target_lang)}",
           "-disposition:s:0", "default", tmp]
    r = run_quiet(cmd, timeout=3600)
    if r.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("could not add the subtitles: " + (r.stdout + r.stderr)[-500:])
    tmp.replace(out)
    return out


def _ass_color(hex_color: str, opacity: int = 100) -> str:
    """#RRGGBB + opacity% -> &HAABBGGRR (ASS alpha: 00 = opaque)."""
    h = hex_color.lstrip("#")
    r, g, b = h[0:2], h[2:4], h[4:6]
    a = round(255 * (100 - max(0, min(100, opacity))) / 100)
    return f"&H{a:02X}{b}{g}{r}".upper()


def style_string(st: HardsubStyle, font_family: str) -> str:
    parts = [f"FontName={font_family}", f"FontSize={st.size}", f"PrimaryColour={_ass_color(st.text_color)}",
             f"MarginV={st.margin_v}", "Shadow=0"]
    if st.box:
        c = _ass_color(st.box_color, st.box_opacity)
        parts += ["BorderStyle=3", f"OutlineColour={c}", f"BackColour={c}", f"Outline={st.outline}"]
    else:
        parts += ["BorderStyle=1", "OutlineColour=&H00000000", f"Outline={max(1, st.outline // 3)}"]
    return ",".join(parts)


def find_font_file(family: str) -> Path | None:
    """Locates the font file so it can be handed to ffmpeg directly
    (fonts installed only for the current Windows user are often invisible to ffmpeg)."""
    want = family.lower().replace(" ", "")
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
                        label = re.sub(r"\s*\(.*\)$", "", n).lower().replace(" ", "")
                        if label == want or label == want + "regular":
                            p = Path(v) if os.path.isabs(v) else Path(os.environ.get("WINDIR", r"C:\Windows")) / "Fonts" / v
                            if p.exists():
                                return p
            except OSError:
                pass
        return None
    dirs = [Path.home() / "Library/Fonts", Path("/Library/Fonts"), Path("/System/Library/Fonts"),
            Path.home() / ".fonts", Path.home() / ".local/share/fonts", Path("/usr/share/fonts")]
    for d in dirs:
        if d.exists():
            for f in d.rglob("*"):
                if f.suffix.lower() in (".ttf", ".otf") and f.stem.lower().replace("-", "").replace(" ", "") in (want, want + "regular"):
                    return f
    return None


def hard(job: Job, tools: Tools, st: HardsubStyle, progress: Progress = None) -> Path:
    out = job.out_video(hard=True)
    work = job.path
    sub = work / "_burn.srt"
    fonts = work / "_fonts"
    shutil.copyfile(job.target_srt, sub)
    fonts.mkdir(exist_ok=True)
    ff = find_font_file(st.font)
    if ff:
        shutil.copy2(ff, fonts / ff.name)
    style = style_string(st, st.font)
    vf = f"subtitles=filename=_burn.srt:fontsdir=_fonts:force_style='{style}'"
    cmd = [tools.ffmpeg(), "-y", "-hide_banner", "-nostdin", "-i", job.video_path, "-vf", vf, "-sn",
           "-c:v", "libx264", "-crf", str(st.crf), "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", "_hard.mp4"]
    p = popen(cmd, cwd=str(work))
    tail = []
    t_re = re.compile(r"time=(\d+):(\d+):([\d.]+)")
    buf = ""
    while True:
        ch = p.stdout.read(1)
        if not ch:
            break
        if ch in "\r\n":
            line, buf = buf, ""
            if line:
                tail = (tail + [line])[-8:]
                m = t_re.search(line)
                if m and progress and job.duration:
                    sec = int(m.group(1)) * 3600 + int(m.group(2)) * 60 + float(m.group(3))
                    progress(min(sec / job.duration, 1.0), f"burning subtitles {sec / 60:.0f}/{job.duration / 60:.0f} min")
        else:
            buf += ch
    p.wait()
    sub.unlink(missing_ok=True)
    shutil.rmtree(fonts, ignore_errors=True)
    tmp = work / "_hard.mp4"
    if p.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("burning subtitles failed:\n" + "\n".join(tail))
    tmp.replace(out)
    return out
