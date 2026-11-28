import json
import os
from pathlib import Path

from subbridge.hardware import Hardware
from subbridge.tools import Tools


def test_finds_cuda12_inside_a_venv(tmp_path, monkeypatch):
    home = Path(os.environ["HOME"])
    venv = home / "projects" / "translate" / ".venv"
    (venv).mkdir(parents=True)
    (venv / "pyvenv.cfg").write_text("home = /usr/bin")
    sp = venv / "lib" / "python3.12" / "site-packages" / "nvidia"
    (sp / "cublas" / "lib").mkdir(parents=True)
    (sp / "cudnn" / "lib").mkdir(parents=True)
    for f in ("libcublas.so.12", "libcublasLt.so.12"):
        (sp / "cublas" / "lib" / f).write_text("x")
    (sp / "cudnn" / "lib" / "libcudnn.so.9").write_text("x")
    monkeypatch.setenv("PATH", "/nonexistent")
    logs = []
    t = Tools(log=logs.append, hw=Hardware(os="linux", arch="x86_64", nvidia="GTX", vram_mb=6000))
    dirs = t.cuda_lib_dirs()
    assert sorted(Path(d).parent.name for d in dirs) == ["cublas", "cudnn"]
    assert t.cuda_ready() and any("already on this computer" in l for l in logs)
    # cached for next time
    assert t.find_cuda12() == dirs


def test_no_cuda12_means_download(monkeypatch):
    monkeypatch.setenv("PATH", "/nonexistent")
    t = Tools(hw=Hardware(os="linux", arch="x86_64", nvidia="GTX", vram_mb=6000))
    assert t.cuda_lib_dirs() == [] and not t.cuda_ready()
