"""Edit a finished translation: change lines in a table, or paste corrected  N|text  lines."""
from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import (QAbstractItemView, QDialog, QDialogButtonBox, QHBoxLayout, QHeaderView, QLabel, QLineEdit,
                               QPlainTextEdit, QPushButton, QTableWidget, QTableWidgetItem, QVBoxLayout)

from ..i18n import tr
from ..job import Job
from ..srt import Cue, fmt_ts, read_srt, write_srt
from ..translate.prompt import parse_lines


class EditDialog(QDialog):
    def __init__(self, job: Job, parent=None):
        super().__init__(parent)
        self.job = job
        self.setWindowTitle(tr("edit_title", job.name))
        self.resize(1000, 680)
        self.cues = read_srt(job.source_srt)
        tgt = {i: c.text for i, c in enumerate(read_srt(job.target_srt), 1)} if job.target_srt.exists() else {}
        done = {int(k): v for k, v in job.translations.items()}

        lay = QVBoxLayout(self)
        h = QLabel(tr("edit_help")); h.setWordWrap(True); lay.addWidget(h)
        row = QHBoxLayout()
        self.find = QLineEdit(); self.find.setPlaceholderText(tr("edit_find")); self.find.textChanged.connect(self._filter)
        row.addWidget(self.find)
        lay.addLayout(row)

        self.table = QTableWidget(len(self.cues), 4)
        self.table.setHorizontalHeaderLabels(["#", tr("q_time"), tr("q_source"), tr("edit_translation")])
        hh = self.table.horizontalHeader()
        hh.setSectionResizeMode(0, QHeaderView.ResizeToContents); hh.setSectionResizeMode(1, QHeaderView.ResizeToContents)
        hh.setSectionResizeMode(2, QHeaderView.Stretch); hh.setSectionResizeMode(3, QHeaderView.Stretch)
        self.table.verticalHeader().setVisible(False)
        self.table.setWordWrap(True)
        self.table.setEditTriggers(QAbstractItemView.DoubleClicked | QAbstractItemView.EditKeyPressed |
                                   QAbstractItemView.AnyKeyPressed)
        for r, c in enumerate(self.cues):
            n = r + 1
            vals = (str(n), fmt_ts(c.start)[:8], c.text, done.get(n) or tgt.get(n, ""))
            for col, v in enumerate(vals):
                it = QTableWidgetItem(v)
                if col < 2:
                    it.setFlags(it.flags() & ~Qt.ItemIsEditable)
                self.table.setItem(r, col, it)
        lay.addWidget(self.table, 1)

        lay.addWidget(QLabel(tr("edit_paste")))
        self.paste = QPlainTextEdit(); self.paste.setMaximumHeight(110); self.paste.setPlaceholderText("12|...")
        lay.addWidget(self.paste)
        b = QPushButton(tr("edit_apply")); b.clicked.connect(self.apply_paste); lay.addWidget(b)
        self.msg = QLabel(); lay.addWidget(self.msg)

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay.addWidget(bb)

    def _filter(self, text: str):
        t = text.strip().lower()
        for r in range(self.table.rowCount()):
            hit = not t or any(t in (self.table.item(r, c).text().lower() if self.table.item(r, c) else "") for c in (2, 3))
            self.table.setRowHidden(r, not hit)

    def apply_paste(self):
        got = parse_lines(self.paste.toPlainText())
        n = 0
        for num, text in got.items():
            if 1 <= num <= len(self.cues) and text:
                self.table.item(num - 1, 3).setText(text)
                n += 1
        self.paste.clear()
        self.msg.setText(tr("edit_applied", n))
        if got:
            self.table.scrollToItem(self.table.item(min(got) - 1, 3))

    def save(self) -> int:
        """Writes the edited source and translation; returns the number of changed lines."""
        changed = 0
        src_changed = False
        new_src = []
        for r, c in enumerate(self.cues):
            n = r + 1
            s = self.table.item(r, 2).text().strip()
            t = self.table.item(r, 3).text().strip()
            if s != c.text:
                src_changed = True
                changed += 1
            new_src.append(Cue(c.start, c.end, s or c.text))
            if t != (self.job.translations.get(str(n)) or ""):
                if t:
                    self.job.translations[str(n)] = t
                changed += 1
        if src_changed:
            write_srt(self.job.source_srt, new_src)
        out = [Cue(c.start, c.end, self.job.translations.get(str(i)) or c.text) for i, c in enumerate(new_src, 1)]
        write_srt(self.job.target_srt, out, bom=True)
        if self.job.state in ("done", "quotes", "translating", "transcribed"):
            self.job.state = "translated"
        self.job.save()
        if changed:
            self.job.note(f"edited {changed} line(s)")
        return changed
