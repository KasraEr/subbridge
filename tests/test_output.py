import shutil
import subprocess

import pytest

from subbridge.job import Job
from subbridge.output import _ass_color, hard, soft, style_string
from subbridge.settings import HardsubStyle
from subbridge.srt import Cue, write_srt

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


class SysTools:
    def ffmpeg(self):
        return shutil.which("ffmpeg")

    def ffprobe(self):
        return shutil.which("ffprobe")


def test_ass_colors():
    assert _ass_color("#FFFFFF") == "&H00FFFFFF"
    assert _ass_color("#102030", 0) == "&HFF302010"
    s = style_string(HardsubStyle(font="Estedad Medium"), "Estedad Medium")
    assert "BorderStyle=3" in s and "FontName=Estedad Medium" in s


@pytest.fixture
def job(tmp_path):
    j = Job.create(tmp_path, "clip (1), test", "x")
    j.video = j.name + ".mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=320x240:rate=10", "-f", "lavfi",
                    "-i", "sine=frequency=440", "-t", "3", "-c:v", "libx264", "-c:a", "aac", "-shortest",
                    str(j.video_path)], check=True)
    write_srt(j.target_srt, [Cue(0.2, 1.5, "سلام دنیا"), Cue(1.6, 2.8, "خط دوم")], bom=True)
    j.duration = 3
    j.save()
    return j


def test_soft_mux(job):
    out = soft(job, SysTools())
    probe = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "stream=codec_type,codec_name:stream_tags=language",
                            "-of", "csv=p=0", str(out)], capture_output=True, text=True).stdout
    assert "mov_text" in probe and "per" in probe


def test_hard_burn(job):
    if "subtitles" not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
        pytest.skip("ffmpeg without libass")
    seen = []
    out = hard(job, SysTools(), HardsubStyle(font="DejaVu Sans"), lambda f, s: seen.append(f))
    assert out.exists() and out.stat().st_size > 1000
    assert not (job.path / "_burn.srt").exists() and not (job.path / "_fonts").exists()


def _with_source(job):
    write_srt(job.source_srt, [Cue(0.2, 1.5, "Hello {world}"), Cue(1.6, 2.8, "Second line")])
    job.spoken_lang = "en"
    job.save()


def test_soft_has_two_tracks(job):
    _with_source(job)
    out = soft(job, SysTools())
    probe = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "s", "-show_entries",
                            "stream=index:stream_tags=language:stream_disposition=default", "-of", "csv=p=0", str(out)],
                           capture_output=True, text=True).stdout.split()
    assert len(probe) == 2 and "per" in probe[0] and "eng" in probe[1]


def test_bilingual_srt_and_ass(job):
    from subbridge.output import bilingual_ass, bilingual_srt
    from subbridge.settings import BilingualStyle
    from subbridge.srt import read_srt
    _with_source(job)
    cues = read_srt(bilingual_srt(job))
    assert cues[0].text == "\u202bسلام دنیا\u202c\nHello {world}"
    top = bilingual_ass(job, HardsubStyle(), BilingualStyle(position="top"))
    assert "Style: Source" in top and ",Source,,0,0,0,,Hello (world)" in top and top.count("Dialogue:") == 4
    stack = bilingual_ass(job, HardsubStyle(), BilingualStyle(position="stack"))
    assert stack.count("Dialogue:") == 2 and "{\\rSource}Hello (world)\\N{\\rTarget}سلام دنیا" in stack


def test_hard_bilingual(job):
    if "subtitles" not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
        pytest.skip("ffmpeg without libass")
    from subbridge.output import hard_bilingual
    from subbridge.settings import BilingualStyle
    _with_source(job)
    out = hard_bilingual(job, SysTools(), HardsubStyle(font="DejaVu Sans"), BilingualStyle(font="DejaVu Sans"))
    assert out.exists() and out.name.endswith("(bilingual hard).mp4")
