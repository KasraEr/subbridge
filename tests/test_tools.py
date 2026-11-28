import os
import shutil
from pathlib import Path

import pytest

from subbridge.hardware import Hardware
from subbridge.tools import Tools

HW = Hardware(os="linux", arch="x86_64", nvidia="GTX", vram_mb=6000)


def _fake_tree(home: Path):
    venv = home / "projects" / "translate" / ".venv"
    venv.mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin")
    sp = venv / "lib" / "python3.12" / "site-packages" / "nvidia"
    (sp / "cublas" / "lib").mkdir(parents=True)
    (sp / "cudnn" / "lib").mkdir(parents=True)
    for f in ("libcublas.so.12", "libcublasLt.so.12"):
        (sp / "cublas" / "lib" / f).write_text("x")
    (sp / "cudnn" / "lib" / "libcudnn.so.9").write_text("x")
    # a Whisper model in some other project's cache, plus an English-only one that must be ignored
    for name in ("faster-whisper-large-v3", "faster-whisper-small.en"):
        snap = home / "work" / "app" / ".cache" / "huggingface" / "hub" / f"models--Systran--{name}" / "snapshots" / "abc"
        snap.mkdir(parents=True)
        (snap / "config.json").write_text("{}")
        with open(snap / "model.bin", "wb") as f:
            f.truncate(60_000_000)
    tools = home / "bin-tools"
    tools.mkdir()
    (tools / "yt-dlp").write_text("#!/bin/sh\n")
    return venv


def test_discover_finds_everything_once(monkeypatch):
    home = Path(os.environ["HOME"])
    _fake_tree(home)
    monkeypatch.setenv("PATH", os.pathsep.join(str(Path(shutil.which(x)).parent) for x in ("ffmpeg", "ffprobe") if shutil.which(x)) or "/nonexistent")
    logs = []
    t = Tools(log=logs.append, hw=HW)
    assert not t.setup_done
    t.discover()
    assert sorted(Path(d).parent.name for d in t.cuda_lib_dirs()) == ["cublas", "cudnn"]
    assert t.reg["yt-dlp"].endswith("bin-tools/yt-dlp")
    assert t.model_path("faster-whisper", "large-v3").endswith("snapshots/abc")
    assert "faster-whisper/small" not in t.reg["models"]          # .en models are skipped
    plan = {i.key: i for i in t.plan("large-v3")}
    assert plan["cuda"].found and plan["model"].found and plan["yt-dlp"].found
    assert not plan["deno"].found
    # a second Tools object reads the saved registry: no new search
    t2 = Tools(hw=HW)
    assert t2.reg["searched"] and t2.model_path("faster-whisper", "large-v3")


def test_setup_downloads_only_missing(monkeypatch):
    home = Path(os.environ["HOME"])
    _fake_tree(home)
    monkeypatch.setenv("PATH", os.pathsep.join(str(Path(shutil.which(x)).parent) for x in ("ffmpeg", "ffprobe") if shutil.which(x)) or "/nonexistent")
    called = []
    t = Tools(hw=HW)
    for k in ("install_ffmpeg", "install_ytdlp", "install_deno", "install_cuda"):
        monkeypatch.setattr(t, k, lambda k=k: called.append(k))
    monkeypatch.setattr(t, "install_model", lambda m: called.append(f"model:{m}"))
    t.setup("large-v3")
    expected = ["install_deno"] + ([] if shutil.which("ffmpeg") else ["install_ffmpeg"])
    assert sorted(called) == sorted(expected)
    assert Tools(hw=HW).setup_done
