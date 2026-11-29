from __future__ import annotations

import os
import shutil
import subprocess
import sys
from pathlib import Path

from PySide6.QtCore import Qt, QUrl
from PySide6.QtGui import QAction, QDesktopServices, QGuiApplication
from PySide6.QtWidgets import (QAbstractItemView, QComboBox, QMenu, QFileDialog, QFormLayout, QHBoxLayout, QHeaderView, QLabel,
                               QLineEdit, QListWidget, QListWidgetItem, QMainWindow, QMessageBox, QPlainTextEdit,
                               QProgressBar, QPushButton, QSplitter, QStackedWidget, QTableWidget, QTableWidgetItem,
                               QTabWidget, QVBoxLayout, QWidget)

from .. import __version__, crashlog, fonts, output
from ..hardware import detect
from ..i18n import tr
from ..job import Job, list_jobs
from ..pipeline import prepare
from ..settings import Settings
from ..srt import fmt_ts, read_srt
from ..tools import Tools
from ..translate.engine import Translator
from ..translate.languages import LANGS, SPOKEN
from . import worker
from .edit_dialog import EditDialog
from .settings_dialog import RulesDialog, SettingsDialog


def open_path(p: Path):
    QDesktopServices.openUrl(QUrl.fromLocalFile(str(p)))


class MainWindow(QMainWindow):
    def __init__(self, settings: Settings):
        super().__init__()
        self.s = settings
        self.job: Job | None = None
        self.busy = None
        self.setWindowTitle(tr("app_title"))
        self.resize(1050, 700)
        self.setAcceptDrops(True)

        # menu
        m = self.menuBar()
        for key, fn in (("settings", self.open_settings), ("rules", self.open_rules), ("about", self.about)):
            a = QAction(tr(key), self); a.triggered.connect(fn); m.addAction(a)

        # left: jobs
        left = QWidget(); ll = QVBoxLayout(left)
        b = QPushButton(tr("new_job")); b.clicked.connect(self.show_new); ll.addWidget(b)
        ll.addWidget(QLabel(tr("jobs")))
        self.jobs = QListWidget(); self.jobs.itemClicked.connect(self._job_clicked); self.jobs.setWordWrap(True)
        self.jobs.setTextElideMode(Qt.ElideRight); ll.addWidget(self.jobs)
        self.jobs.setContextMenuPolicy(Qt.CustomContextMenu)
        self.jobs.customContextMenuRequested.connect(self._jobs_menu)
        cb = QPushButton(tr("jobs_clear")); cb.clicked.connect(self.clear_jobs); ll.addWidget(cb)
        hint = QLabel(tr("jobs_hint")); hint.setWordWrap(True); hint.setStyleSheet("color:gray; font-size:11px"); ll.addWidget(hint)

        # right: pages
        self.pages = QStackedWidget()
        self.pages.addWidget(self._new_page())
        self.pages.addWidget(self._job_page())
        self.pages.addWidget(self._setup_page())

        split = QSplitter(); split.addWidget(left); split.addWidget(self.pages); split.setSizes([260, 790])
        self.setCentralWidget(split)
        if not self.s.keep_history:
            self._hide_all_jobs()
        self.refresh_jobs()
        if not Tools().setup_done:
            self.show_setup()

    # ================================================================== first-time setup
    def _setup_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        t = QLabel(tr("setup_title")); t.setStyleSheet("font-size:16px; font-weight:bold;"); lay.addWidget(t)
        d = QLabel(tr("setup_text")); d.setWordWrap(True); lay.addWidget(d)
        v = QLabel(tr("setup_vpn")); v.setWordWrap(True); v.setStyleSheet("color:gray"); lay.addWidget(v)
        self.s_table = QTableWidget(0, 3)
        self.s_table.setHorizontalHeaderLabels([tr("setup_item"), tr("setup_status"), tr("setup_where")])
        hh = self.s_table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents); hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch)
        self.s_table.setEditTriggers(QAbstractItemView.NoEditTriggers)
        lay.addWidget(self.s_table, 1)
        self.s_bar = QProgressBar(); lay.addWidget(self.s_bar)
        self.s_text = QLabel(); self.s_text.setStyleSheet("color:gray"); lay.addWidget(self.s_text)
        self.s_btn = QPushButton(tr("setup_start")); self.s_btn.setMinimumHeight(38); self.s_btn.clicked.connect(self._run_setup)
        lay.addWidget(self.s_btn)
        self.s_log = QPlainTextEdit(); self.s_log.setReadOnly(True); self.s_log.setMaximumHeight(140)
        self.s_log.setLayoutDirection(Qt.LeftToRight); lay.addWidget(self.s_log)
        return w

    def _s_logline(self, s: str):
        crashlog.write(s)
        self.s_log.appendPlainText(s)

    def _s_progress(self, f: float, s: str):
        if f < 0:
            self.s_bar.setRange(0, 0)
        else:
            self.s_bar.setRange(0, 1000); self.s_bar.setValue(int(f * 1000))
        self.s_text.setText(s)

    def _fill_setup(self):
        items = Tools().plan(self.s.whisper_model)
        self.s_table.setRowCount(len(items))
        missing = 0
        for r, it in enumerate(items):
            missing += not it.found
            vals = (it.label, tr("setup_found") if it.found else tr("setup_missing"), it.found or it.size)
            for c, val in enumerate(vals):
                self.s_table.setItem(r, c, QTableWidgetItem(val))
        self.s_table.resizeRowsToContents()
        self.s_btn.setText(tr("setup_start") if missing else tr("setup_finish"))
        self.s_btn.setEnabled(True)
        self.s_bar.setRange(0, 1); self.s_bar.setValue(1 if not missing else 0)
        self.s_text.setText("")

    def show_setup(self, reset: bool = False):
        self.pages.setCurrentIndex(2)
        self.s_btn.setEnabled(False)
        self.s_text.setText(tr("setup_scanning")); self.s_bar.setRange(0, 0)

        def task(log, progress, cancel):
            t = Tools(log, progress)
            if reset:
                t.reset()
            if not t.reg.get("searched"):
                t.discover()
            return True

        self.busy = worker.start(self, task, on_done=lambda _: self._setup_step_done(), on_fail=self._setup_failed,
                                 on_log=self._s_logline, on_progress=self._s_progress)

    def _setup_step_done(self):
        self.busy = None
        self._fill_setup()

    def _setup_failed(self, msg):
        self.busy = None
        QMessageBox.warning(self, tr("error"), msg)
        self._fill_setup()

    def _run_setup(self):
        self.s_btn.setEnabled(False)

        def task(log, progress, cancel):
            Tools(log, progress).setup(self.s.whisper_model)
            return True

        def done(_):
            self.busy = None
            self._fill_setup()
            self.s_text.setText(tr("setup_ok"))
            QMessageBox.information(self, tr("setup_title"), tr("setup_ok"))
            self.show_new()

        self.busy = worker.start(self, task, on_done=done, on_fail=self._setup_failed,
                                 on_log=self._s_logline, on_progress=self._s_progress)

    # ================================================================== new-job page
    def _new_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        lab = QLabel(tr("input_label")); lab.setWordWrap(True); lay.addWidget(lab)
        row = QHBoxLayout()
        self.inp = QLineEdit(); self.inp.setMinimumHeight(34); self.inp.setLayoutDirection(Qt.LeftToRight)
        row.addWidget(self.inp)
        b = QPushButton(tr("browse")); b.clicked.connect(self._browse); row.addWidget(b)
        lay.addLayout(row)
        f = QFormLayout()
        self.name = QLineEdit(); f.addRow(tr("name"), self.name)
        self.spoken = QComboBox()
        for code in SPOKEN:
            self.spoken.addItem(tr("detect") if not code else f"{LANGS[code][1]} ({code})", code)
        self.spoken.setCurrentIndex(max(0, self.spoken.findData(self.s.spoken_lang)))
        f.addRow(tr("spoken"), self.spoken)
        self.target = QComboBox()
        for code, (en, native, *_r) in LANGS.items():
            self.target.addItem(f"{native} ({en})", code)
        self.target.setCurrentIndex(max(0, self.target.findData(self.s.target_lang)))
        f.addRow(tr("target"), self.target)
        lay.addLayout(f)
        self.start_btn = QPushButton(tr("start")); self.start_btn.setMinimumHeight(40)
        self.start_btn.setStyleSheet("font-size:15px; font-weight:bold;")
        self.start_btn.clicked.connect(self.start)
        lay.addWidget(self.start_btn)
        hw = QLabel(tr("machine", detect().describe())); hw.setStyleSheet("color:gray"); lay.addWidget(hw)
        lay.addStretch()
        return w

    def _browse(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("browse"), str(Path.home()),
                                           "Video/Audio (*.mp4 *.mkv *.mov *.avi *.webm *.m4v *.mp3 *.m4a *.wav *.flac *.ogg);;*")
        if f:
            self.inp.setText(f)

    def dragEnterEvent(self, e):
        if e.mimeData().hasUrls() or e.mimeData().hasText():
            e.acceptProposedAction()

    def dropEvent(self, e):
        md = e.mimeData()
        if md.hasUrls():
            u = md.urls()[0]
            self.inp.setText(u.toLocalFile() if u.isLocalFile() else u.toString())
        elif md.hasText():
            self.inp.setText(md.text().strip())
        self.show_new()

    def show_new(self):
        self.pages.setCurrentIndex(0)
        self.jobs.clearSelection()

    # ================================================================== job page
    def _job_page(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        self.j_title = QLabel(); self.j_title.setStyleSheet("font-size:16px; font-weight:bold;"); self.j_title.setWordWrap(True)
        self.j_state = QLabel(); self.j_state.setWordWrap(True)
        top = QHBoxLayout(); top.addWidget(self.j_title, 1)
        b = QPushButton(tr("open_folder")); b.clicked.connect(lambda: self.job and open_path(self.job.path)); top.addWidget(b)
        lay.addLayout(top); lay.addWidget(self.j_state)
        prow = QHBoxLayout()
        self.bar = QProgressBar(); self.bar.setTextVisible(True); prow.addWidget(self.bar, 1)
        self.stop_btn = QPushButton(tr("cancel")); self.stop_btn.clicked.connect(self.stop); prow.addWidget(self.stop_btn)
        lay.addLayout(prow)
        self.bar_text = QLabel(); self.bar_text.setStyleSheet("color:gray"); lay.addWidget(self.bar_text)

        self.steps = QStackedWidget(); lay.addWidget(self.steps, 1)
        self.steps.addWidget(QWidget())                 # 0: nothing (busy)
        self.steps.addWidget(self._translate_step())    # 1
        self.steps.addWidget(self._quotes_step())       # 2
        self.steps.addWidget(self._output_step())       # 3

        self.logbox = QPlainTextEdit(); self.logbox.setReadOnly(True); self.logbox.setMaximumBlockCount(3000)
        self.logbox.setLayoutDirection(Qt.LeftToRight)
        tabs = QTabWidget(); tabs.addTab(self.logbox, tr("show_log")); tabs.setMaximumHeight(170)
        lay.addWidget(tabs)
        return w

    def _translate_step(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        self.auto_btn = QPushButton(); self.auto_btn.clicked.connect(self.translate_api); lay.addWidget(self.auto_btn)
        self.man_head = QLabel(tr("tr_manual_head")); self.man_head.setWordWrap(True); lay.addWidget(self.man_head)
        self.parts_row = QHBoxLayout(); lay.addLayout(self.parts_row)
        pb = QPushButton(tr("paste_answer")); pb.setMinimumHeight(36); pb.setStyleSheet("font-weight:bold;")
        pb.clicked.connect(self.paste_from_clipboard); lay.addWidget(pb)
        lay.addWidget(QLabel(tr("or_type")))
        self.paste = QPlainTextEdit(); self.paste.setPlaceholderText(tr("paste_here")); lay.addWidget(self.paste, 1)
        b = QPushButton(tr("import")); b.clicked.connect(self.import_manual); lay.addWidget(b)
        self.import_msg = QLabel(); lay.addWidget(self.import_msg)
        return w

    def _quotes_step(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        h = QLabel(tr("q_head")); h.setWordWrap(True); lay.addWidget(h)
        self.qtable = QTableWidget(0, 4)
        self.qtable.setHorizontalHeaderLabels([tr("q_ref"), tr("q_time"), tr("q_source"), tr("q_official")])
        hh = self.qtable.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents); hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch); hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.qtable.setWordWrap(True)
        self.qtable.setEditTriggers(QAbstractItemView.AllEditTriggers)
        lay.addWidget(self.qtable, 2)
        row = QHBoxLayout()
        self.q_api = QPushButton(tr("q_fill_api")); self.q_api.clicked.connect(self.quotes_api); row.addWidget(self.q_api)
        self.q_copy = QPushButton(tr("q_copy")); self.q_copy.clicked.connect(self.quotes_copy); row.addWidget(self.q_copy)
        b = QPushButton(tr("q_insert")); b.clicked.connect(self.quotes_insert); row.addWidget(b)
        b = QPushButton(tr("q_skip")); b.clicked.connect(self.quotes_skip); row.addWidget(b)
        lay.addLayout(row)
        self.q_paste = QPlainTextEdit(); self.q_paste.setPlaceholderText(tr("paste_here")); self.q_paste.setMaximumHeight(130)
        lay.addWidget(self.q_paste)
        self.q_import = QPushButton(tr("import")); self.q_import.clicked.connect(self.quotes_import); lay.addWidget(self.q_import)
        return w

    def _output_step(self) -> QWidget:
        w = QWidget(); lay = QVBoxLayout(w)
        for key, fn in (("make_soft", self.make_soft), ("make_hard", self.make_hard), ("make_bi_hard", self.make_bi_hard),
                        ("make_bi_srt", self.make_bi_srt), ("edit_btn", self.edit_translation), ("style", self.open_settings),
                        ("open_srt", lambda: self.job and open_path(self.job.target_srt))):
            b = QPushButton(tr(key)); b.setMinimumHeight(34); b.clicked.connect(fn); lay.addWidget(b)
        self.out_msg = QLabel(); self.out_msg.setWordWrap(True); lay.addWidget(self.out_msg)
        lay.addStretch()
        return w

    # ================================================================== jobs
    def refresh_jobs(self):
        self.jobs.clear()
        hidden = set(self.s.hidden_jobs or [])
        for j in list_jobs(self.s.jobs_path()):
            if j.folder in hidden and not (self.job and self.job.folder == j.folder):
                continue
            it = QListWidgetItem(f"{j.name}\n   {tr('st_' + j.state)}")
            it.setData(Qt.UserRole, j.folder)
            self.jobs.addItem(it)

    def _hide_all_jobs(self):
        self.s.hidden_jobs = sorted(set(self.s.hidden_jobs or []) | {j.folder for j in list_jobs(self.s.jobs_path())})
        self.s.save()

    def _jobs_menu(self, pos):
        item = self.jobs.itemAt(pos)
        if not item or self.busy:
            return
        folder = item.data(Qt.UserRole)
        m = QMenu(self)
        a_open = m.addAction(tr("open_folder"))
        a_hide = m.addAction(tr("jobs_remove"))
        a_del = m.addAction(tr("jobs_delete"))
        act = m.exec(self.jobs.mapToGlobal(pos))
        if act == a_open:
            open_path(Path(folder))
        elif act == a_hide:
            self._forget(folder)
        elif act == a_del:
            name = item.text().split("\n")[0]
            if QMessageBox.question(self, tr("jobs_delete"), tr("jobs_delete_q", name)) == QMessageBox.Yes:
                try:
                    shutil.rmtree(folder)
                except Exception as e:
                    QMessageBox.warning(self, tr("error"), str(e))
                self._forget(folder)

    def _forget(self, folder: str):
        self.s.hidden_jobs = sorted(set(self.s.hidden_jobs or []) | {folder})
        self.s.save()
        if self.job and self.job.folder == folder:
            self.job = None
            self.show_new()
        self.refresh_jobs()

    def clear_jobs(self):
        if self.busy:
            return
        if QMessageBox.question(self, tr("jobs_clear"), tr("jobs_clear_q")) == QMessageBox.Yes:
            self._hide_all_jobs()
            self.job = None
            self.show_new()
            self.refresh_jobs()

    def _job_clicked(self, item):
        if self.busy:
            return
        self.open_job(Job.load(item.data(Qt.UserRole)))

    def open_job(self, job: Job):
        self.job = job
        self.pages.setCurrentIndex(1)
        self.j_title.setText(job.name)
        self.logbox.setPlainText("\n".join(job.log))
        self.show_state()

    def show_state(self):
        j = self.job
        self.j_state.setText(tr("st_" + j.state) + (f"   ·   {j.subs_origin}" if j.subs_origin else ""))
        busy = bool(self.busy)
        self.stop_btn.setVisible(busy)
        self.bar.setVisible(busy)
        self.bar_text.setVisible(busy)
        if busy:
            self.steps.setCurrentIndex(0)
        elif j.state in ("transcribed", "translating"):
            self._fill_translate_step()
            self.steps.setCurrentIndex(1)
        elif j.state == "quotes":
            self._fill_quotes()
            self.steps.setCurrentIndex(2)
        elif j.state in ("translated", "done"):
            self.steps.setCurrentIndex(3)
        else:
            self.steps.setCurrentIndex(0)

    # ================================================================== busy helpers
    def _log(self, s: str):
        crashlog.write(s)
        self.logbox.appendPlainText(s)

    def _progress(self, f: float, s: str):
        if f < 0:
            self.bar.setRange(0, 0)
        else:
            self.bar.setRange(0, 1000); self.bar.setValue(int(f * 1000))
        self.bar_text.setText(s)

    def _run(self, fn, *args, then=None):
        def done(res):
            self.busy = None
            if isinstance(res, Job):
                self.job = res
            if self.job:
                try:
                    self.job = Job.load(self.job.folder)
                except Exception:
                    pass
            self.refresh_jobs()
            if then:
                then(res)
            if self.job:
                self.open_job(self.job)

        def fail(msg):
            self.busy = None
            QMessageBox.warning(self, tr("error"), msg)
            self.refresh_jobs()
            if self.job:
                self.open_job(Job.load(self.job.folder))
            else:
                self.show_new()

        self.busy = worker.start(self, fn, *args, on_done=done, on_fail=fail, on_log=self._log, on_progress=self._progress)
        self.bar.setRange(0, 0)
        if self.job:
            self.show_state()

    def stop(self):
        if self.busy:
            self.busy.cancel.set()
            self.bar_text.setText(tr("working"))

    # ================================================================== step 1: prepare
    def start(self):
        if not Tools().setup_done:
            self.show_setup(); return
        src = self.inp.text().strip().strip('"')
        if not src:
            QMessageBox.information(self, "", tr("need_input")); return
        self.s.spoken_lang = self.spoken.currentData()
        self.s.target_lang = self.target.currentData()
        self.s.save()
        self.job = None
        self.pages.setCurrentIndex(1)
        self.j_title.setText(self.name.text().strip() or src)
        self.j_state.setText(tr("st_new")); self.logbox.clear()
        self.steps.setCurrentIndex(0)
        self.stop_btn.setVisible(True); self.bar.setVisible(True); self.bar_text.setVisible(True)

        def task(src, name, log, progress, cancel):
            return prepare(src, name, self.s, log, progress, cancel)

        def after(job):
            self.inp.clear(); self.name.clear()
            if job and job.state == "transcribed" and self.s.provider != "manual" and self.s.get_api_key():
                self.translate_api()

        self._run(task, src, self.name.text().strip(), then=after)

    # ================================================================== step 2: translate
    def _translator(self) -> Translator:
        return Translator(self.job, self.s)

    def _fill_translate_step(self):
        api = self.s.provider != "manual"
        self.auto_btn.setVisible(api)
        self.auto_btn.setText(tr("tr_auto", tr("p_" + self.s.provider)))
        while self.parts_row.count():
            it = self.parts_row.takeAt(0)
            if it.widget():
                it.widget().deleteLater()
        t = self._translator()
        parts = t.manual_parts()
        self._parts = parts
        for i in range(len(parts)):
            b = QPushButton(tr("copy_part", i + 1) + (f"  ({tr('part', i + 1, len(parts))})" if len(parts) > 1 else ""))
            b.setMinimumHeight(34)
            b.clicked.connect(lambda _=False, i=i: self._copy(self._parts[i]))
            self.parts_row.addWidget(b)
        miss = len(t.missing())
        self.import_msg.setText(tr("imported", len(t.cues) - miss, miss) if miss < len(t.cues) else "")

    def _copy(self, text: str):
        QGuiApplication.clipboard().setText(text)
        self.statusBar().showMessage(tr("copied"), 3000)

    def paste_from_clipboard(self):
        from ..translate.prompt import parse_lines
        text = QGuiApplication.clipboard().text()
        if not parse_lines(text):
            QMessageBox.information(self, "", tr("nothing_to_paste")); return
        self.paste.setPlainText(text)
        self.import_manual()

    def import_manual(self):
        t = self._translator()
        n, miss = t.import_manual(self.paste.toPlainText())
        self.paste.clear()
        self.import_msg.setText(tr("imported", n, len(miss)))
        self.job = Job.load(self.job.folder)
        self.refresh_jobs()
        self.open_job(self.job)

    def translate_api(self):
        if not self.s.get_api_key() and self.s.provider == "anthropic":
            QMessageBox.information(self, "", tr("need_key")); return

        def task(job, log, progress, cancel):
            Translator(job, self.s, log, progress, cancel).run_api()
            return job

        self._run(task, self.job)

    # ================================================================== step 3: quotes
    def _fill_quotes(self):
        cues = read_srt(self.job.source_srt)
        qs = self.job.quote_objs()
        self.qtable.setRowCount(len(qs))
        for r, q in enumerate(qs):
            t = fmt_ts(cues[q.lines[0] - 1].start)[:8] if q.lines else ""
            for c, val in enumerate((q.ref, t, q.source, q.official)):
                it = QTableWidgetItem(val)
                if c < 3:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.qtable.setItem(r, c, it)
        self.qtable.resizeRowsToContents()
        api = self.s.provider != "manual"
        self.q_api.setVisible(api)
        self.q_paste.setVisible(not api); self.q_import.setVisible(not api); self.q_copy.setVisible(not api)

    def _save_quotes(self) -> bool:
        any_ = False
        for r in range(self.qtable.rowCount()):
            txt = (self.qtable.item(r, 3).text() if self.qtable.item(r, 3) else "").strip()
            self.job.quotes[r]["official"] = txt
            any_ = any_ or bool(txt)
        self.job.save()
        return any_

    def quotes_api(self):
        if not self._save_quotes():
            QMessageBox.information(self, "", tr("q_none")); return

        def task(job, log, progress, cancel):
            progress(-1, tr("working"))
            Translator(job, self.s, log, progress, cancel).fill_quotes_api()
            return job

        self._run(task, self.job)

    def quotes_copy(self):
        if not self._save_quotes():
            QMessageBox.information(self, "", tr("q_none")); return
        prompts = self._translator().quote_prompts()
        self._copy("\n\n=====\n\n".join(p for _, p in prompts))

    def quotes_import(self):
        self._save_quotes()
        t = self._translator()
        t.import_quote_answer(self.q_paste.toPlainText())
        self.q_paste.clear()
        self.open_job(Job.load(self.job.folder)); self.refresh_jobs()

    def quotes_insert(self):
        if not self._save_quotes():
            QMessageBox.information(self, "", tr("q_none")); return
        self._translator().place_all_as_is()
        self.open_job(Job.load(self.job.folder)); self.refresh_jobs()

    def quotes_skip(self):
        self._save_quotes()
        self._translator().leave_quotes_as_is()
        self.open_job(Job.load(self.job.folder)); self.refresh_jobs()

    # ================================================================== step 4: output
    def make_soft(self):
        def task(job, log, progress, cancel):
            progress(-1, tr("working"))
            out = output.soft(job, Tools(log, progress))
            job.note(f"created {out.name}"); job.set_state("done")
            return out
        self._run(task, self.job, then=lambda out: self.out_msg.setText(tr("made", Path(out).name)))

    def _fonts_ok(self, families: list[str]) -> bool:
        text = " ".join(c.text for c in read_srt(self.job.target_srt)) if self.job.target_srt.exists() else ""
        probs = []
        for fam in dict.fromkeys(families):
            probs += fonts.check(fam, text)
        if not probs:
            return True
        lines = []
        for p in probs:
            kind, _, rest = p.partition(":")
            fam, _, chars = rest.partition(":")
            lines.append(tr(kind, fam, chars))
        return QMessageBox.question(self, tr("font_title"), "\n\n".join(lines) + "\n\n" + tr("font_continue")) == QMessageBox.Yes

    def make_hard(self):
        if not self._fonts_ok([self.s.hardsub.font]):
            return

        def task(job, log, progress, cancel):
            out = output.hard(job, Tools(log, progress), self.s.hardsub, progress)
            job.note(f"created {out.name}"); job.set_state("done")
            return out
        self._run(task, self.job, then=lambda out: self.out_msg.setText(tr("made", Path(out).name)))

    def make_bi_hard(self):
        if not self._fonts_ok([self.s.hardsub.font]):
            return

        def task(job, log, progress, cancel):
            out = output.hard_bilingual(job, Tools(log, progress), self.s.hardsub, self.s.bilingual, progress)
            job.note(f"created {out.name}"); job.set_state("done")
            return out
        self._run(task, self.job, then=lambda out: self.out_msg.setText(tr("made", Path(out).name)))

    def make_bi_srt(self):
        out = output.bilingual_srt(self.job)
        self.job.note(f"created {out.name}")
        self.out_msg.setText(tr("made", out.name))

    def edit_translation(self):
        if not self.job or self.busy:
            return
        d = EditDialog(self.job, self)
        if d.exec():
            n = d.save()
            self.out_msg.setText(tr("edit_saved", n))
            self.open_job(Job.load(self.job.folder)); self.refresh_jobs()

    def report_last_crash(self):
        d = crashlog.log_dir()
        box = QMessageBox(self)
        box.setWindowTitle(tr("crash_title"))
        box.setText(tr("crash_text", str(d)))
        ob = box.addButton(tr("open_folder"), QMessageBox.ActionRole)
        box.addButton(QMessageBox.Ok)
        box.exec()
        if box.clickedButton() == ob:
            open_path(d)

    # ================================================================== menu
    def open_settings(self):
        d = SettingsDialog(self.s, self)
        if d.exec():
            if d.recheck and not self.busy:
                self.show_setup(reset=True)
                return
            self.refresh_jobs()
            if self.job:
                self.show_state()

    def open_rules(self):
        lang = self.job.target_lang if self.job else self.s.target_lang
        RulesDialog(lang, self).exec()

    def about(self):
        QMessageBox.about(self, tr("about"), tr("about_text", __version__))
