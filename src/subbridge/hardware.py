"""Detects what the machine can use for speech recognition."""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys
from dataclasses import dataclass
from functools import lru_cache

from .util import run_quiet


@dataclass
class Hardware:
    os: str            # win32 | darwin | linux
    arch: str          # x86_64 | arm64
    nvidia: str = ""   # GPU name, if any
    vram_mb: int = 0

    @property
    def apple_silicon(self) -> bool:
        return self.os == "darwin" and self.arch == "arm64"

    def engine(self) -> str:
        """faster-whisper on NVIDIA/CPU, mlx-whisper on Apple Silicon."""
        return "mlx" if self.apple_silicon else "faster-whisper"

    def default_model(self) -> str:
        if self.nvidia and self.vram_mb >= 4500:
            return "large-v3"
        if self.apple_silicon:
            return "large-v3"           # MLX on the Apple GPU is fast enough
        return "large-v3-turbo"         # CPU or small GPU: the turbo model is ~4x faster

    def describe(self) -> str:
        if self.nvidia:
            return f"NVIDIA {self.nvidia} ({self.vram_mb // 1024} GB)"
        if self.apple_silicon:
            return "Apple Silicon (GPU via MLX)"
        return f"CPU ({self.arch})"


@lru_cache(maxsize=1)
def detect() -> Hardware:
    arch = platform.machine().lower()
    arch = "arm64" if arch in ("arm64", "aarch64") else "x86_64"
    hw = Hardware(os=sys.platform if sys.platform in ("win32", "darwin") else "linux", arch=arch)
    if hw.os != "darwin":
        smi = shutil.which("nvidia-smi")
        if not smi and hw.os == "win32":
            cand = r"C:\Windows\System32\nvidia-smi.exe"
            smi = cand if os.path.exists(cand) else None
        if smi:
            try:
                out = run_quiet([smi, "--query-gpu=name,memory.total", "--format=csv,noheader,nounits"], timeout=15).stdout
                name, mem = out.strip().splitlines()[0].split(",")
                hw.nvidia, hw.vram_mb = name.strip(), int(float(mem))
            except Exception:
                pass
    return hw
