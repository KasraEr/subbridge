"""Speech recognition: faster-whisper (NVIDIA GPU or CPU) or mlx-whisper (Apple Silicon)."""
from __future__ import annotations

import os
import sys
import threading
import time
from pathlib import Path

from . import paths
from .srt import Segment, Word, cues_from_segments
from .tools import Tools
from .util import Log, Progress

SR = 16000


class Cancelled(Exception):
    pass


def load_audio(tools: Tools, wav: Path):
    import numpy as np
    import subprocess
    from .util import NO_WINDOW
    raw = subprocess.run([tools.ffmpeg(), "-nostdin", "-v", "error", "-i", str(wav), "-f", "s16le", "-ac", "1", "-ar", str(SR), "-"],
                         capture_output=True, check=True, creationflags=NO_WINDOW).stdout
    return np.frombuffer(raw, np.int16).astype(np.float32) / 32768.0


def _cuda_dll_dirs(tools: Tools) -> None:
    for d in tools.cuda_lib_dirs():
        if sys.platform == "win32":
            os.add_dll_directory(d)
        os.environ["PATH"] = d + os.pathsep + os.environ.get("PATH", "")
        os.environ["LD_LIBRARY_PATH"] = d + os.pathsep + os.environ.get("LD_LIBRARY_PATH", "")


class Transcriber:
    def __init__(self, tools: Tools, model: str = "auto", log: Log = None, progress: Progress = None,
                 cancel: threading.Event | None = None):
        self.tools = tools
        self.hw = tools.hw
        self.engine = self.hw.engine()
        self.model = self.hw.default_model() if model in ("", "auto") else model
        self.log = log or (lambda s: None)
        self.progress = progress or (lambda f, s: None)
        self.cancel = cancel or threading.Event()
        self.used = ""

    # ------------------------------------------------------------------ public
    def run(self, wav: Path, language: str = "") -> tuple[list, str, float]:
        """Returns (cues, language, seconds_taken)."""
        audio = load_audio(self.tools, wav)
        dur = len(audio) / SR
        self.log(f"Audio: {dur / 60:.1f} min - engine {self.engine}, model {self.model}, {self.hw.describe()}")
        t0 = time.time()
        if self.engine == "mlx":
            try:
                segs, lang = self._mlx(audio, language, dur)
            except ImportError:
                self.log("MLX is not available; using faster-whisper on the CPU")
                self.engine = "faster-whisper"
                segs, lang = self._faster(audio, language, dur)
        else:
            segs, lang = self._faster(audio, language, dur)
        return cues_from_segments(segs), lang, time.time() - t0

    # ------------------------------------------------------------------ faster-whisper
    def _load_fw(self, device: str, ctype: str):
        from faster_whisper import WhisperModel
        repo = self.tools.model_repo("faster-whisper", self.model)
        root = str(paths.models_dir())
        for cache in (root, None):          # our folder, then the standard Hugging Face cache (reuse earlier downloads)
            try:
                return WhisperModel(repo, device=device, compute_type=ctype, download_root=cache, local_files_only=True)
            except Exception as e:
                if "CUDA" in str(e) or "cuBLAS" in str(e) or "cudnn" in str(e).lower():
                    raise
        self.log(f"Downloading the {self.model} model (one time, up to 3 GB) ...")
        self.progress(-1, f"model {self.model}")
        return WhisperModel(repo, device=device, compute_type=ctype, download_root=root)

    def _detect(self, model, audio) -> str:
        """Votes over 30-second samples spread across the recording; the opening often has
        music, silence or a phrase in another language that fools a single check."""
        votes: dict[str, float] = {}
        n = len(audio)
        for frac in (0.15, 0.3, 0.45, 0.6, 0.75, 0.9):
            a = int(n * frac)
            chunk = audio[a:a + 30 * SR]
            if len(chunk) < 5 * SR:
                continue
            try:
                lang, prob, _ = model.detect_language(chunk)
            except Exception:
                _, inf = model.transcribe(chunk, beam_size=1, without_timestamps=True)
                lang, prob = inf.language, inf.language_probability
            votes[lang] = votes.get(lang, 0) + prob
        lang = max(votes, key=votes.get) if votes else "en"
        self.log("Detected language: " + lang + "  " + ", ".join(f"{k}:{v:.1f}" for k, v in sorted(votes.items(), key=lambda x: -x[1])[:3]))
        return lang

    def _faster(self, audio, language: str, dur: float):
        if self.hw.nvidia:
            _cuda_dll_dirs(self.tools)
            attempts = [("cuda", "float16"), ("cuda", "int8_float16"), ("cpu", "int8")]
        else:
            attempts = [("cpu", "int8")]
        last = None
        for device, ctype in attempts:
            try:
                model = self._load_fw(device, ctype)
                lang = language or self._detect(model, audio)
                segs_iter, info = model.transcribe(audio, language=lang, beam_size=5, vad_filter=True,
                                                   vad_parameters={"min_silence_duration_ms": 500},
                                                   condition_on_previous_text=False, word_timestamps=True)
                segs = []
                for s in segs_iter:
                    if self.cancel.is_set():
                        raise Cancelled()
                    segs.append(Segment(s.start, s.end, s.text, [Word(w.start, w.end, w.word) for w in (s.words or [])]))
                    self.progress(min(s.end / dur, 1.0) if dur else -1, s.text.strip()[:70])
                self.used = f"faster-whisper {self.model} {device}/{ctype}"
                return segs, lang
            except Cancelled:
                raise
            except Exception as e:
                last = e
                self.log(f"{device}/{ctype} did not work: {str(e).splitlines()[0][:160]}")
        raise RuntimeError(f"speech recognition failed: {last}")

    # ------------------------------------------------------------------ mlx (Apple Silicon)
    def _mlx(self, audio, language: str, dur: float):
        import mlx_whisper
        repo = self.tools.model_repo("mlx", self.model)
        os.environ.setdefault("HF_HOME", str(paths.models_dir()))
        self.log("Transcribing on the Apple GPU (MLX); the first run downloads the model ...")
        self.progress(-1, "mlx")
        res = mlx_whisper.transcribe(audio, path_or_hf_repo=repo, language=language or None,
                                     word_timestamps=True, condition_on_previous_text=False, verbose=None)
        segs = [Segment(s["start"], s["end"], s["text"], [Word(w["start"], w["end"], w["word"]) for w in s.get("words", [])])
                for s in res.get("segments", [])]
        self.used = f"mlx-whisper {self.model}"
        return segs, res.get("language") or language or "en"
