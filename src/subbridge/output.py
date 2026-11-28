"""Final videos: subtitles as a selectable track, or burned into the picture."""
from __future__ import annotations

import os
import re
import shutil
import sys
from pathlib import Path

from .job import Job
from .settings import BilingualStyle, HardsubStyle
from .srt import Cue, fmt_ts, read_srt, write_srt
from .tools import Tools
from .translate.languages import iso3, name
from .util import Progress, popen, run_quiet


def soft(job: Job, tools: Tools) -> Path:
    """Video with the translation as the default subtitle track and the original language as a second,
    selectable track."""
    out = job.out_video(hard=False)
    ext = out.suffix
    codec = "mov_text" if ext == ".mp4" else "srt"
    tmp = out.with_name("_tmp" + ext)
    src_lang = job.spoken_lang or "en"
    cmd = [tools.ffmpeg(), "-y", "-v", "error", "-i", job.video_path, "-sub_charenc", "UTF-8", "-i", job.target_srt]
    has_src = job.source_srt.exists()
    if has_src:
        cmd += ["-sub_charenc", "UTF-8", "-i", job.source_srt]
    cmd += ["-map", "0:v?", "-map", "0:a?", "-map", "1:0"] + (["-map", "2:0"] if has_src else [])
    cmd += ["-c", "copy", "-c:s", codec,
            "-metadata:s:s:0", f"language={iso3(job.target_lang)}", "-metadata:s:s:0", f"title={name(job.target_lang)}",
            "-disposition:s:0", "default"]
    if has_src:
        cmd += ["-metadata:s:s:1", f"language={iso3(src_lang)}", "-metadata:s:s:1", f"title={name(src_lang)}",
                "-disposition:s:1", "0"]
    cmd += [tmp]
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


def _ass_time(t: float) -> str:
    cs = max(0, int(round(t * 100)))
    h, cs = divmod(cs, 360000)
    m, cs = divmod(cs, 6000)
    sec, cs = divmod(cs, 100)
    return f"{h}:{m:02}:{sec:02}.{cs:02}"


def _ass_text(t: str) -> str:
    return t.replace("\\", "/").replace("{", "(").replace("}", ")").replace("\r\n", "\n").replace("\n", "\\N")


def _ass_style(name_: str, font: str, size: int, color: str, box: bool, box_color: str, box_opacity: int,
               outline: int, alignment: int, margin_v: int) -> str:
    if box:
        bc = _ass_color(box_color, box_opacity)
        border, oc, back, ol = 3, bc, bc, outline
    else:
        border, oc, back, ol = 1, "&H00000000", "&H00000000", max(1, outline // 3)
    return (f"Style: {name_},{font},{size},{_ass_color(color)},{_ass_color(color)},{oc},{back},0,0,0,0,100,100,0,0,"
            f"{border},{ol},0,{alignment},20,20,{margin_v},1")


def bilingual_cues(job: Job) -> list[tuple[Cue, str]]:
    """(translated cue, original text) pairs - both files share the same timing."""
    tgt, src = read_srt(job.target_srt), read_srt(job.source_srt)
    return [(c, src[i].text if i < len(src) else "") for i, c in enumerate(tgt)]


def bilingual_srt(job: Job) -> Path:
    """One subtitle file with both languages in every line (translation first, original under it)."""
    out = job.path / f"{job.name}.bilingual.srt"
    write_srt(out, [Cue(c.start, c.end, f"{c.text}\n{src}".strip()) for c, src in bilingual_cues(job)], bom=True)
    return out


def bilingual_ass(job: Job, st: HardsubStyle, bs: BilingualStyle) -> str:
    top = bs.position == "top"
    # 384x288 is libass's default canvas for SRT, so sizes mean the same as in single-language burning
    lines = ["[Script Info]", "ScriptType: v4.00+", "PlayResX: 384", "PlayResY: 288", "WrapStyle: 0",
             "ScaledBorderAndShadow: yes", "", "[V4+ Styles]",
             "Format: Name, Fontname, Fontsize, PrimaryColour, SecondaryColour, OutlineColour, BackColour, Bold, Italic, "
             "Underline, StrikeOut, ScaleX, ScaleY, Spacing, Angle, BorderStyle, Outline, Shadow, Alignment, MarginL, "
             "MarginR, MarginV, Encoding",
             _ass_style("Target", st.font, st.size, st.text_color, st.box, st.box_color, st.box_opacity, st.outline, 2, st.margin_v),
             _ass_style("Source", bs.font, bs.size, bs.text_color, bs.box, bs.box_color, bs.box_opacity, max(2, st.outline - 2),
                        8 if top else 2, bs.margin_v if top else st.margin_v),
             "", "[Events]", "Format: Layer, Start, End, Style, Name, MarginL, MarginR, MarginV, Effect, Text"]
    for c, src in bilingual_cues(job):
        a, b = _ass_time(c.start), _ass_time(c.end)
        if top:
            lines.append(f"Dialogue: 0,{a},{b},Target,,0,0,0,,{_ass_text(c.text)}")
            if src:
                lines.append(f"Dialogue: 0,{a},{b},Source,,0,0,0,,{_ass_text(src)}")
        else:
            body = (f"{{\\rSource}}{_ass_text(src)}\\N{{\\rTarget}}" if src else "") + _ass_text(c.text)
            lines.append(f"Dialogue: 0,{a},{b},Target,,0,0,0,,{body}")
    return "\n".join(lines) + "\n"


def _burn(job: Job, tools: Tools, sub_name: str, sub_text: str | None, fonts: list[str], style: str, out: Path,
          crf: int, progress: Progress) -> Path:
    work = job.path
    sub = work / sub_name
    if sub_text is None:
        shutil.copyfile(job.target_srt, sub)
    else:
        sub.write_text(sub_text, encoding="utf-8-sig")
    fdir = work / "_fonts"
    fdir.mkdir(exist_ok=True)
    for fam in dict.fromkeys(fonts):
        ff = find_font_file(fam)
        if ff:
            shutil.copy2(ff, fdir / ff.name)
    vf = f"subtitles=filename={sub_name}:fontsdir=_fonts" + (f":force_style='{style}'" if style else "")
    cmd = [tools.ffmpeg(), "-y", "-hide_banner", "-nostdin", "-i", job.video_path, "-vf", vf, "-sn",
           "-c:v", "libx264", "-crf", str(crf), "-preset", "veryfast", "-c:a", "aac", "-b:a", "160k", "_hard.mp4"]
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
    shutil.rmtree(fdir, ignore_errors=True)
    tmp = work / "_hard.mp4"
    if p.returncode != 0 or not tmp.exists():
        tmp.unlink(missing_ok=True)
        raise RuntimeError("burning subtitles failed:\n" + "\n".join(tail))
    tmp.replace(out)
    return out


def hard(job: Job, tools: Tools, st: HardsubStyle, progress: Progress = None) -> Path:
    return _burn(job, tools, "_burn.srt", None, [st.font], style_string(st, st.font), job.out_video(hard=True),
                 st.crf, progress)


def hard_bilingual(job: Job, tools: Tools, st: HardsubStyle, bs: BilingualStyle, progress: Progress = None) -> Path:
    out = job.path / f"{job.name} (bilingual hard).mp4"
    return _burn(job, tools, "_burn.ass", bilingual_ass(job, st, bs), [st.font, bs.font], "", out, st.crf, progress)
