import os
import subprocess

import pytest

from subbridge.job import Job
from subbridge.settings import HardsubStyle, Settings
from subbridge.srt import Cue, read_srt, write_srt
from subbridge.translate.engine import Translator
from subbridge.translate.reference import Reference, spread
from subbridge.transcribe import find_gaps


def test_reference_lookup(tmp_path):
    f = tmp_path / "ref.txt"
    f.write_text("39:1|یک\n39:2|دو\n39:3|سه\nArt. 5|ماده‌ی پنج\n", encoding="utf-8")
    r = Reference(f)
    assert len(r) == 4
    assert r.lookup("39:2") == "دو"
    assert r.lookup("۳۹:۱-۳") == "یک دو سه"
    assert r.lookup("Quran 39:1–2") == "یک دو"
    assert r.lookup("art. 5") == "ماده‌ی پنج"
    assert r.lookup("39:3-5") == "" and r.lookup("?") == ""


def test_spread_keeps_all_words():
    words = "a b c d e f g h i j".split()
    parts = spread(" ".join(words), ["hello there friend", "x", "long long long line here"])
    assert " ".join(parts).split() == words and len(parts) == 3 and all(parts)


def test_fill_from_reference(tmp_path):
    ref = tmp_path / "ref.txt"
    ref.write_text("39:1|این تنزیل کتابی آسمانی است از طرف خدا.\n39:2|ما این کتاب را فرستادیم.\n", encoding="utf-8")
    s = Settings(protect_quotes=True, references={"fa": str(ref)})
    job = Job.create(tmp_path / "jobs", "v", "x.mp4")
    write_srt(job.source_srt, [Cue(i, i + 1, t) for i, t in enumerate(
        ["He says", "this is the revelation of the scripture from God", "we sent down this book", "end", "other ⟦"], 1)])
    job.target_lang = "fa"; job.save()
    tr = Translator(job, s)
    tr.import_manual("1|او می‌گوید\n2|⟦Q:39:1-2⟧\n3|⟦Q:39:1-2⟧\n4|پایان\n5|⟦Q:12:1⟧")
    job = Job.load(job.folder)
    assert job.state == "quotes" and [q["ref"] for q in job.quotes] == ["12:1"]
    t2, t3 = job.translations["2"], job.translations["3"]
    assert "⟦" not in t2 + t3 and (t2 + " " + t3).split() == "این تنزیل کتابی آسمانی است از طرف خدا. ما این کتاب را فرستادیم.".split()


def test_find_gaps():
    assert find_gaps([(260, 300)], [(260, 268.6), (283.5, 300)]) == [(268.9, 283.2)] or \
        [tuple(round(x, 1) for x in g) for g in find_gaps([(260, 300)], [(260, 268.6), (283.5, 300)])] == [(268.9, 283.2)]
    assert find_gaps([(0, 10)], [(0, 4.5), (5.5, 10)]) == []
    assert find_gaps([(0, 3)], []) == [(0, 3)]


def test_style_rtl_and_font():
    from subbridge.fonts import bundled_fonts, find_font_file, missing_chars
    from subbridge.output import rtl_text, style_string
    assert "Encoding=-1" in style_string(HardsubStyle(), "Vazirmatn Medium")
    assert rtl_text("۹:۲۴ سلام.\nدو") == "‫۹:۲۴ سلام.‬\n‫دو‬"
    assert bundled_fonts() and find_font_file("Vazirmatn Medium") == bundled_fonts()[0]
    assert missing_chars(bundled_fonts()[0], "سلام، لا الله «می‌شود» (۹:۲۴)") == []
    assert missing_chars(bundled_fonts()[0], "中") == ["中"]


def test_settings_font_migration(tmp_path, monkeypatch):
    from subbridge import paths
    p = tmp_path / "settings.json"
    monkeypatch.setattr(paths, "settings_path", lambda: p)
    p.write_text('{"target_lang": "fa", "hardsub": {"font": "Estedad Medium"}}', encoding="utf-8")
    s = Settings.load()
    assert s.hardsub.font == "Vazirmatn Medium" and s.font_v == 1
    s.hardsub.font = "Estedad Medium"; s.save()
    assert Settings.load().hardsub.font == "Estedad Medium"     # only once


def test_burn_vazirmatn_rtl(tmp_path):
    if "subtitles" not in subprocess.run(["ffmpeg", "-hide_banner", "-filters"], capture_output=True, text=True).stdout:
        pytest.skip("ffmpeg without libass")
    from subbridge.output import hard

    class T:
        def ffmpeg(self): return "ffmpeg"
    j = Job.create(tmp_path, "rtl", "x")
    j.video = "rtl.mp4"
    subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=gray:size=640x360:rate=5", "-t", "1",
                    "-c:v", "libx264", str(j.video_path)], check=True)
    write_srt(j.target_srt, [Cue(0, 1, "۹:۲۴ اشهد ان لا اله الا الله.")], bom=True)
    j.duration = 1; j.save()
    out = hard(j, T(), HardsubStyle(font="Vazirmatn Medium"))
    assert out.exists() and out.stat().st_size > 1000


def test_edit_dialog_and_job_list(tmp_path):
    pytest.importorskip("PySide6")
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication
    from subbridge.gui.edit_dialog import EditDialog
    from subbridge.gui.main_window import MainWindow
    from subbridge.tools import Tools
    app = QApplication.instance() or QApplication([])
    t = Tools(); t.reg.update({"setup_done": True, "searched": "x"}); t._save_reg()
    s = Settings(jobs_dir=str(tmp_path / "jobs"))
    job = Job.create(s.jobs_path(), "edit me", "x.mp4")
    write_srt(job.source_srt, [Cue(i, i + 1, f"line {i}") for i in range(1, 5)])
    job.translations = {str(i): f"خط {i}" for i in range(1, 5)}
    job.set_state("done")
    d = EditDialog(job)
    d.table.item(1, 3).setText("خط دوم اصلاح‌شده")
    d.paste.setPlainText("4|خط چهارم تازه")
    d.apply_paste()
    assert d.save() == 2
    j = Job.load(job.folder)
    assert j.state == "translated" and [c.text for c in read_srt(j.target_srt)][1:] == ["خط دوم اصلاح‌شده", "خط 3", "خط چهارم تازه"]
    w = MainWindow(s)
    assert w.jobs.count() == 1
    w._forget(job.folder)
    assert w.jobs.count() == 0 and job.path.exists()
    w.close()


def test_crashlog(tmp_path, monkeypatch):
    from subbridge import crashlog, paths
    monkeypatch.setattr(paths, "data_dir", lambda: tmp_path)
    monkeypatch.setattr(crashlog, "_dir", None)
    assert crashlog.install() is False
    crashlog.write("hello step")
    assert crashlog.install() is True          # no clean close in between = previous run crashed
    crashlog.closed_normally()
    d = tmp_path / "logs"
    assert "hello step" in (d / "subbridge.log").read_text(encoding="utf-8") and (d / "crash.log").exists()
    assert not (d / "running").exists()
    import faulthandler
    faulthandler.disable()
