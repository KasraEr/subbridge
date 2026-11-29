from __future__ import annotations

from PySide6.QtGui import QColor, QFontDatabase
from PySide6.QtWidgets import (QCheckBox, QColorDialog, QComboBox, QDialog, QDialogButtonBox, QFileDialog,
                               QFormLayout, QHBoxLayout, QLabel, QLineEdit, QPlainTextEdit, QPushButton, QSpinBox,
                               QTabWidget, QVBoxLayout, QWidget)

from ..i18n import tr
from ..settings import Settings
from ..translate.api import DEFAULTS
from ..translate.languages import LANGS
from ..translate.rules import rules_file


class ColorButton(QPushButton):
    def __init__(self, color: str):
        super().__init__()
        self.set(color)
        self.clicked.connect(self.pick)

    def set(self, color: str):
        self.color = color
        self.setStyleSheet(f"background:{color}; min-width:60px; border:1px solid #888;")

    def pick(self):
        c = QColorDialog.getColor(QColor(self.color), self)
        if c.isValid():
            self.set(c.name())


BUILT_IN_FONTS = ["Vazirmatn Medium"]


def font_picker(current: str) -> QComboBox:
    """Editable list of fonts. Weight names can be typed too (e.g. "Estedad Medium"); the built-in
    Vazirmatn Medium comes first."""
    c = QComboBox()
    c.setEditable(True)
    names = BUILT_IN_FONTS + [f for f in QFontDatabase.families() if f not in BUILT_IN_FONTS]
    c.addItems(names)
    c.setCurrentText(current)
    return c


class SettingsDialog(QDialog):
    def __init__(self, s: Settings, parent=None):
        super().__init__(parent)
        self.s = s
        self.setWindowTitle(tr("settings"))
        self.setMinimumWidth(560)
        tabs = QTabWidget()

        # ---- general
        g = QWidget(); f = QFormLayout(g)
        self.ui_lang = QComboBox(); self.ui_lang.addItem("فارسی", "fa"); self.ui_lang.addItem("English", "en")
        self.ui_lang.setCurrentIndex(0 if s.ui_lang == "fa" else 1)
        f.addRow(tr("s_ui_lang"), self._with_note(self.ui_lang, tr("s_restart")))
        self.target = QComboBox()
        for code, (en, native, *_r) in LANGS.items():
            self.target.addItem(f"{native} ({en})", code)
        self.target.setCurrentIndex(max(0, self.target.findData(s.target_lang)))
        f.addRow(tr("target"), self.target)
        self.jobs = QLineEdit(str(s.jobs_path()))
        b = QPushButton("…"); b.clicked.connect(self._pick_dir)
        row = QHBoxLayout(); row.addWidget(self.jobs); row.addWidget(b)
        f.addRow(tr("s_jobs_dir"), row)
        self.recheck = False
        self.keep = QCheckBox(tr("s_keep_history")); self.keep.setChecked(s.keep_history)
        f.addRow(self.keep)
        rb = QPushButton(tr("recheck")); rb.clicked.connect(self._recheck)
        f.addRow(rb)
        tabs.addTab(g, tr("s_general"))

        # ---- speech recognition
        r = QWidget(); f = QFormLayout(r)
        self.model = QComboBox()
        self.model.addItem(tr("s_model_auto"), "auto")
        for m in ("large-v3", "large-v3-turbo", "medium", "small"):
            self.model.addItem(m, m)
        self.model.setCurrentIndex(max(0, self.model.findData(s.whisper_model)))
        f.addRow(tr("s_model"), self.model)
        self.cleanup = QComboBox()
        for k in ("off", "light", "strong"):
            self.cleanup.addItem(tr(f"s_clean_{k}"), k)
        self.cleanup.setCurrentIndex(max(0, self.cleanup.findData(s.audio_cleanup)))
        f.addRow(tr("s_cleanup"), self.cleanup)
        tabs.addTab(r, tr("s_recog"))

        # ---- translation
        t = QWidget(); f = QFormLayout(t)
        self.provider = QComboBox()
        for k in ("manual", "anthropic", "openai"):
            self.provider.addItem(tr(f"p_{k}"), k)
        self.provider.setCurrentIndex(max(0, self.provider.findData(s.provider)))
        self.provider.currentIndexChanged.connect(self._provider_changed)
        f.addRow(tr("s_provider"), self.provider)
        self.key = QLineEdit(s.get_api_key()); self.key.setEchoMode(QLineEdit.Password)
        f.addRow(tr("s_key"), self.key)
        self.api_model = QLineEdit(s.api_model)
        f.addRow(tr("s_api_model"), self.api_model)
        self.base = QLineEdit(s.api_base)
        f.addRow(tr("s_base"), self.base)
        self.protect = QCheckBox(tr("s_protect")); self.protect.setChecked(s.protect_quotes)
        f.addRow(self.protect)
        self.ref = QLineEdit(s.reference_file(s.target_lang)); self.ref.setPlaceholderText(tr("s_ref_none"))
        rb2 = QPushButton("…"); rb2.clicked.connect(self._pick_ref)
        row2 = QHBoxLayout(); row2.addWidget(self.ref); row2.addWidget(rb2)
        f.addRow(tr("s_ref"), row2)
        rh = QLabel(tr("s_ref_help")); rh.setWordWrap(True); rh.setStyleSheet("color:gray"); f.addRow(rh)
        tabs.addTab(t, tr("s_translation"))
        self._provider_changed()

        # ---- burned-in subtitles
        st = s.hardsub
        h = QWidget(); f = QFormLayout(h)
        self.font = font_picker(st.font)
        f.addRow(tr("s_font"), self.font)
        self.size = QSpinBox(); self.size.setRange(8, 80); self.size.setValue(st.size)
        f.addRow(tr("s_size"), self.size)
        self.text_color = ColorButton(st.text_color)
        f.addRow(tr("s_text_color"), self.text_color)
        self.box = QCheckBox(); self.box.setChecked(st.box)
        f.addRow(tr("s_box"), self.box)
        self.box_color = ColorButton(st.box_color)
        f.addRow(tr("s_box_color"), self.box_color)
        self.opacity = QSpinBox(); self.opacity.setRange(0, 100); self.opacity.setValue(st.box_opacity)
        f.addRow(tr("s_opacity"), self.opacity)
        self.margin = QSpinBox(); self.margin.setRange(0, 300); self.margin.setValue(st.margin_v)
        f.addRow(tr("s_margin"), self.margin)
        tabs.addTab(h, tr("s_subs"))

        # ---- bilingual
        bs = s.bilingual
        bw = QWidget(); f = QFormLayout(bw)
        hl = QLabel(tr("s_bi_help")); hl.setWordWrap(True); f.addRow(hl)
        self.bi_pos = QComboBox()
        self.bi_pos.addItem(tr("s_bi_top"), "top"); self.bi_pos.addItem(tr("s_bi_stack"), "stack")
        self.bi_pos.setCurrentIndex(max(0, self.bi_pos.findData(bs.position)))
        f.addRow(tr("s_bi_pos"), self.bi_pos)
        self.bi_font = font_picker(bs.font); f.addRow(tr("s_font"), self.bi_font)
        self.bi_size = QSpinBox(); self.bi_size.setRange(8, 80); self.bi_size.setValue(bs.size); f.addRow(tr("s_size"), self.bi_size)
        self.bi_color = ColorButton(bs.text_color); f.addRow(tr("s_text_color"), self.bi_color)
        self.bi_box = QCheckBox(); self.bi_box.setChecked(bs.box); f.addRow(tr("s_box"), self.bi_box)
        self.bi_box_color = ColorButton(bs.box_color); f.addRow(tr("s_box_color"), self.bi_box_color)
        self.bi_opacity = QSpinBox(); self.bi_opacity.setRange(0, 100); self.bi_opacity.setValue(bs.box_opacity)
        f.addRow(tr("s_opacity"), self.bi_opacity)
        self.bi_margin = QSpinBox(); self.bi_margin.setRange(0, 300); self.bi_margin.setValue(bs.margin_v)
        f.addRow(tr("s_bi_margin"), self.bi_margin)
        tabs.addTab(bw, tr("s_bi"))

        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self); lay.addWidget(tabs); lay.addWidget(bb)

    def _with_note(self, w, note):
        box = QWidget(); l = QHBoxLayout(box); l.setContentsMargins(0, 0, 0, 0)
        l.addWidget(w); n = QLabel(note); n.setStyleSheet("color:gray"); l.addWidget(n); l.addStretch()
        return box

    def _recheck(self):
        self.recheck = True
        self.accept()

    def _pick_dir(self):
        d = QFileDialog.getExistingDirectory(self, tr("s_jobs_dir"), self.jobs.text())
        if d:
            self.jobs.setText(d)

    def _pick_ref(self):
        f, _ = QFileDialog.getOpenFileName(self, tr("s_ref"), self.ref.text() or "", "Text (*.txt *.tsv);;*")
        if f:
            self.ref.setText(f)

    def _provider_changed(self):
        p = self.provider.currentData()
        api = p != "manual"
        for w in (self.key, self.api_model):
            w.setEnabled(api)
        self.base.setEnabled(p == "openai")
        if p in DEFAULTS:
            self.api_model.setPlaceholderText(DEFAULTS[p]["model"])
            self.base.setPlaceholderText(DEFAULTS[p]["base"])

    def accept(self):
        s = self.s
        s.ui_lang = self.ui_lang.currentData()
        s.target_lang = self.target.currentData()
        s.jobs_dir = self.jobs.text().strip()
        s.whisper_model = self.model.currentData()
        s.audio_cleanup = self.cleanup.currentData()
        s.provider = self.provider.currentData()
        s.api_model = self.api_model.text().strip()
        s.api_base = self.base.text().strip()
        s.protect_quotes = self.protect.isChecked()
        s.keep_history = self.keep.isChecked()
        refs = dict(s.references or {})
        if self.ref.text().strip():
            refs[s.target_lang] = self.ref.text().strip()
        else:
            refs.pop(s.target_lang, None)
        s.references = refs
        if s.provider != "manual":
            s.set_api_key(self.key.text().strip())
        st = s.hardsub
        st.font = self.font.currentText().strip() or "Vazirmatn Medium"
        st.size = self.size.value()
        st.text_color = self.text_color.color
        st.box = self.box.isChecked()
        st.box_color = self.box_color.color
        st.box_opacity = self.opacity.value()
        st.margin_v = self.margin.value()
        bs = s.bilingual
        bs.position = self.bi_pos.currentData()
        bs.font = self.bi_font.currentText().strip() or "Arial"
        bs.size = self.bi_size.value()
        bs.text_color = self.bi_color.color
        bs.box = self.bi_box.isChecked()
        bs.box_color = self.bi_box_color.color
        bs.box_opacity = self.bi_opacity.value()
        bs.margin_v = self.bi_margin.value()
        s.save()
        super().accept()


class RulesDialog(QDialog):
    def __init__(self, lang: str, parent=None):
        super().__init__(parent)
        self.file = rules_file(lang)
        self.setWindowTitle(f"{tr('rules')} - {LANGS.get(lang, (lang,))[0]}")
        self.resize(640, 420)
        self.edit = QPlainTextEdit(self.file.read_text(encoding="utf-8"))
        bb = QDialogButtonBox(QDialogButtonBox.Save | QDialogButtonBox.Cancel)
        bb.accepted.connect(self.accept); bb.rejected.connect(self.reject)
        lay = QVBoxLayout(self)
        help_ = QLabel(tr("rules_help")); help_.setWordWrap(True)
        lay.addWidget(help_); lay.addWidget(self.edit); lay.addWidget(bb)

    def accept(self):
        self.file.write_text(self.edit.toPlainText(), encoding="utf-8")
        super().accept()
