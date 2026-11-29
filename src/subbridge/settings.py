"""User settings (JSON in the data folder). The API key goes to the system keychain when possible."""
from __future__ import annotations

import json
from dataclasses import asdict, dataclass, field

from . import paths

KEYRING_SERVICE = "SubBridge"


@dataclass
class HardsubStyle:
    font: str = "Vazirmatn Medium"   # built into the app (resources/fonts)
    size: int = 20
    text_color: str = "#FFFFFF"
    box: bool = True
    box_color: str = "#000000"
    box_opacity: int = 100          # percent
    outline: int = 6                # box padding (box on) or outline width (box off)
    margin_v: int = 25
    crf: int = 20


@dataclass
class BilingualStyle:
    """Look of the original-language line in bilingual subtitles."""
    position: str = "top"           # top = top of the picture | stack = right above the translation
    font: str = "Arial"
    size: int = 16
    text_color: str = "#FFFFFF"
    box: bool = True
    box_color: str = "#000000"
    box_opacity: int = 60
    margin_v: int = 20              # distance from the top edge (position=top)


@dataclass
class Settings:
    ui_lang: str = "en"                 # en | fa (English by default; Persian in Settings)
    target_lang: str = "fa"
    spoken_lang: str = ""               # "" = detect
    jobs_dir: str = ""
    whisper_model: str = "auto"         # auto | large-v3 | large-v3-turbo | medium | small
    audio_cleanup: str = "light"        # off | light | strong
    provider: str = "manual"            # manual | anthropic | openai
    api_model: str = ""
    api_base: str = ""                  # OpenAI-compatible base URL (OpenAI, OpenRouter, Gemini, Ollama...)
    batch_lines: int = 150
    protect_quotes: bool = False        # mark passages read word for word, to insert their official translation
    references: dict = field(default_factory=dict)   # target language -> file of official translations (REF|text)
    keep_history: bool = True           # show earlier jobs in the side list
    hidden_jobs: list = field(default_factory=list)  # job folders removed from the list (files kept)
    font_v: int = 0                     # one-time font migration marker
    hardsub: HardsubStyle = field(default_factory=HardsubStyle)
    bilingual: BilingualStyle = field(default_factory=BilingualStyle)

    def jobs_path(self):
        from pathlib import Path
        p = Path(self.jobs_dir) if self.jobs_dir else paths.default_jobs_dir()
        p.mkdir(parents=True, exist_ok=True)
        return p

    # ---- persistence ----
    @classmethod
    def load(cls) -> "Settings":
        p = paths.settings_path()
        s = cls()
        if p.exists():
            try:
                d = json.loads(p.read_text(encoding="utf-8"))
                hs = d.pop("hardsub", {}) or {}
                bs = d.pop("bilingual", {}) or {}
                for k, v in d.items():
                    if hasattr(s, k):
                        setattr(s, k, v)
                s.hardsub = HardsubStyle(**{k: v for k, v in hs.items() if k in HardsubStyle.__dataclass_fields__})
                s.bilingual = BilingualStyle(**{k: v for k, v in bs.items() if k in BilingualStyle.__dataclass_fields__})
            except Exception:
                pass
        if s.font_v < 1:
            # 0.4.0: Persian subtitles default to the built-in Vazirmatn Medium (renders Persian reliably)
            if s.target_lang == "fa" or s.hardsub.font in ("Vazirmatn", ""):
                s.hardsub.font = "Vazirmatn Medium"
            s.font_v = 1
            if p.exists():
                s.save()
        return s

    def reference_file(self, lang: str) -> str:
        return (self.references or {}).get(lang, "")

    def save(self) -> None:
        paths.settings_path().write_text(json.dumps(asdict(self), ensure_ascii=False, indent=2), encoding="utf-8")

    # ---- API key ----
    def get_api_key(self) -> str:
        try:
            import keyring
            return keyring.get_password(KEYRING_SERVICE, self.provider) or ""
        except Exception:
            f = paths.data_dir() / f"key_{self.provider}.txt"
            return f.read_text(encoding="utf-8").strip() if f.exists() else ""

    def set_api_key(self, key: str) -> None:
        try:
            import keyring
            if key:
                keyring.set_password(KEYRING_SERVICE, self.provider, key)
            else:
                try:
                    keyring.delete_password(KEYRING_SERVICE, self.provider)
                except Exception:
                    pass
            return
        except Exception:
            f = paths.data_dir() / f"key_{self.provider}.txt"
            if key:
                f.write_text(key, encoding="utf-8")
            elif f.exists():
                f.unlink()
