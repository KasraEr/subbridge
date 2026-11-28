import os

import pytest

pytest.importorskip("PySide6")
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")


def test_gui_states(tmp_path):
    from PySide6.QtWidgets import QApplication
    from subbridge.gui.main_window import MainWindow
    from subbridge.gui.settings_dialog import SettingsDialog, RulesDialog
    from subbridge.i18n import set_lang
    from subbridge.job import Job
    from subbridge.settings import Settings
    from subbridge.srt import Cue, write_srt
    from subbridge.translate.engine import Translator

    from subbridge.tools import Tools
    app = QApplication.instance() or QApplication([])
    t = Tools(); t.reg.update({"setup_done": True, "searched": "x"}); t._save_reg()
    for lang in ("fa", "en"):
        set_lang(lang)
        s = Settings(jobs_dir=str(tmp_path / "jobs"), ui_lang=lang)
        job = Job.create(s.jobs_path(), f"v-{lang}", "x.mp4")
        write_srt(job.source_srt, [Cue(i, i + 1, f"line {i}") for i in range(1, 5)])
        job.set_state("transcribed")
        w = MainWindow(s)
        w.open_job(job)
        assert w.steps.currentIndex() == 1
        from PySide6.QtGui import QGuiApplication
        QGuiApplication.clipboard().setText("1|a\n2|⟦Q:Art. 3⟧\n3|c\n4|d")
        w.paste_from_clipboard()
        assert w.job.state == "quotes" and w.steps.currentIndex() == 2 and w.qtable.rowCount() == 1
        w.qtable.item(0, 3).setText("official text")
        w.quotes_copy()
        w.q_paste.setPlainText("2|official text")
        w.quotes_import()
        assert w.job.state == "translated" and w.steps.currentIndex() == 3
        SettingsDialog(s, w); RulesDialog("fa", w)
        w.close()
