import shutil
import subprocess

import pytest

from subbridge.output import soft
from subbridge.pipeline import prepare
from subbridge.settings import Settings
from subbridge.srt import Cue, read_srt, write_srt
from subbridge.tools import Tools
from subbridge.translate.engine import Translator

pytestmark = pytest.mark.skipif(not shutil.which("ffmpeg"), reason="needs ffmpeg")


def test_local_file_with_embedded_subs(tmp_path):
    src_srt = tmp_path / "in.srt"
    write_srt(src_srt, [Cue(0.2, 1.0, "Hello there."), Cue(1.2, 2.5, "All human beings are born free and equal.")])
    video = tmp_path / "My Talk.mkv"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "testsrc=size=160x120:rate=5", "-f", "lavfi",
                    "-i", "sine", "-i", str(src_srt), "-t", "3", "-map", "0", "-map", "1", "-map", "2",
                    "-c:v", "libx264", "-c:a", "aac", "-c:s", "srt", "-metadata:s:s:0", "language=eng",
                    str(video)], check=True)
    s = Settings(jobs_dir=str(tmp_path / "jobs"), target_lang="fa")
    logs = []
    tools = Tools()
    tools.reg.update({"setup_done": True, "searched": "x", "ffmpeg": shutil.which("ffmpeg"), "ffprobe": shutil.which("ffprobe")})
    tools._save_reg()
    job = prepare(str(video), "", s, logs.append, lambda f, m: None, tools=tools)
    assert job.state == "transcribed" and job.subs_origin.startswith("embedded:eng")
    assert job.video == "My Talk.mkv" and job.duration > 2
    assert [c.text for c in read_srt(job.source_srt)] == ["Hello there.", "All human beings are born free and equal."]

    tr = Translator(job, s)
    tr.import_manual("1|سلام.\n2|⟦Q:Art. 1⟧")
    assert job.state == "quotes"
    job.quotes[0]["official"] = "تمام افراد بشر آزاد و برابر به دنیا می‌آیند."
    tr.import_quote_answer("2|تمام افراد بشر آزاد و برابر به دنیا می‌آیند.")
    assert job.state == "translated"

    out = soft(job, Tools())
    assert out.name == "My Talk (subtitled).mkv" and out.exists()
    # same input again resumes the same job instead of starting over
    again = prepare(str(video), "", s, logs.append, lambda f, m: None, tools=tools)
    assert again.folder == job.folder and again.state == "translated"
