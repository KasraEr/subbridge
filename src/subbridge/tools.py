"""Checks for the helper tools and installs whatever is missing into SubBridge's own data folder.
Nothing is installed system-wide."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from pathlib import Path

from . import paths
from .hardware import Hardware, detect
from .util import Log, Progress, download, extract, run_quiet


def manifest() -> dict:
    return json.loads(paths.resource("tools.json").read_text(encoding="utf-8"))


class ToolError(RuntimeError):
    pass


class Tools:
    def __init__(self, log: Log = None, progress: Progress = None, hw: Hardware | None = None):
        self.log = log or (lambda s: None)
        self.progress = progress or (lambda f, s: None)
        self.hw = hw or detect()
        self.dir = paths.tools_dir()
        self.m = manifest()

    # ------------------------------------------------------------------ paths
    def _local(self, name: str) -> Path:
        return self.dir / paths.exe(name)

    def ffmpeg(self) -> str:
        return self._find("ffmpeg")

    def ffprobe(self) -> str:
        return self._find("ffprobe")

    def ytdlp(self) -> str:
        p = self._local("yt-dlp")
        if not p.exists():
            raise ToolError("yt-dlp is not installed")
        return str(p)

    def deno(self) -> str | None:
        p = self._local("deno")
        return str(p) if p.exists() else shutil.which("deno")

    def _find(self, name: str) -> str:
        p = self._local(name)
        if p.exists():
            return str(p)
        sysp = shutil.which(name)
        if sysp:
            return sysp
        raise ToolError(f"{name} is not installed")

    def env(self) -> dict:
        """Environment for child processes: our tools first on PATH (yt-dlp finds deno and ffmpeg there)."""
        e = os.environ.copy()
        e["PATH"] = str(self.dir) + os.pathsep + e.get("PATH", "")
        e["PYTHONIOENCODING"] = "utf-8"
        return e

    # ------------------------------------------------------------------ checks
    def has_ffmpeg(self) -> bool:
        try:
            out = run_quiet([self.ffmpeg(), "-hide_banner", "-filters"], timeout=30).stdout
            run_quiet([self.ffprobe(), "-version"], timeout=30)
            return " subtitles " in out      # needs libass for burned-in subtitles
        except Exception:
            return False

    def status(self, need_download: bool = True) -> dict:
        st = {"ffmpeg": self.has_ffmpeg()}
        if need_download:
            st["yt-dlp"] = self._local("yt-dlp").exists()
            st["deno"] = bool(self.deno())
        if self.hw.nvidia and self.hw.os in ("win32", "linux"):
            st["cuda"] = self.cuda_ready()
        return st

    # ------------------------------------------------------------------ install
    def ensure(self, need_download: bool = True) -> None:
        if not self.has_ffmpeg():
            self.install_ffmpeg()
        if need_download:
            if not self._local("yt-dlp").exists():
                self.install_ytdlp()
            else:
                self.update_ytdlp()
            if not self.deno():
                self.install_deno()
        if self.hw.nvidia and self.hw.os in ("win32", "linux") and not self.cuda_ready():
            self.install_cuda()

    def install_ffmpeg(self) -> None:
        self.log("Installing ffmpeg ...")
        items = self.m["ffmpeg"][self.hw.os]
        for it in items:
            arc = self.dir / "_dl" / (it.get("archive") or it["url"].rsplit("/", 1)[-1])
            download(it["url"], arc, self.progress, "ffmpeg")
            extract(arc, self.dir, it["files"])
            arc.unlink(missing_ok=True)
        if not self.has_ffmpeg():
            raise ToolError("ffmpeg was downloaded but does not work (or lacks libass)")
        self.log("ffmpeg ready")

    def install_ytdlp(self) -> None:
        self.log("Installing yt-dlp ...")
        p = self._local("yt-dlp")
        download(self.m["yt-dlp"][self.hw.os], p, self.progress, "yt-dlp")
        if sys.platform != "win32":
            p.chmod(0o755)
        self.log("yt-dlp ready")

    def update_ytdlp(self) -> None:
        """YouTube changes often; yt-dlp updates itself at most once a day."""
        stamp = self.dir / ".ytdlp_checked"
        if stamp.exists() and time.time() - stamp.stat().st_mtime < 86400:
            return
        try:
            out = run_quiet([self._local("yt-dlp"), "-U"], timeout=180, env=self.env()).stdout.strip().splitlines()
            self.log("yt-dlp: " + (out[-1] if out else "checked"))
            stamp.touch()
        except Exception as e:
            self.log(f"yt-dlp update skipped: {e}")

    def install_deno(self) -> None:
        self.log("Installing deno (JavaScript runtime that yt-dlp needs for YouTube) ...")
        key = f"{self.hw.os}-{self.hw.arch}"
        url = self.m["deno"].get(key)
        if not url:
            self.log(f"no deno build for {key}; continuing without it")
            return
        arc = self.dir / "_dl" / "deno.zip"
        download(url, arc, self.progress, "deno")
        extract(arc, self.dir, [paths.exe("deno")])
        arc.unlink(missing_ok=True)
        self.log("deno ready")

    # ------------------------------------------------------------------ CUDA (NVIDIA only)
    CUDA12_FILES = {"win32": ("cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll"),
                    "linux": ("libcublas.so.12", "libcublasLt.so.12", "libcudnn.so.9")}

    def cuda_ready(self) -> bool:
        return bool(self.cuda_lib_dirs())

    def cuda_lib_dirs(self) -> list[str]:
        d = paths.cuda_dir()
        if (d / ".complete").exists():
            return [str(d)]
        return self.find_cuda12()

    def find_cuda12(self) -> list[str]:
        """CUDA 12 cuBLAS/cuDNN that are already on this computer (a CUDA 12 toolkit, cuDNN 9, or the
        nvidia-* pip packages inside a Python environment), so they are not downloaded a second time."""
        need = self.CUDA12_FILES.get(self.hw.os)
        if not need:
            return []
        cache = paths.cuda_dir() / "found.json"
        if cache.exists():
            try:
                dirs = json.loads(cache.read_text(encoding="utf-8"))
                if self._covers(dirs, need):
                    return dirs
            except Exception:
                pass
        found: dict[str, str] = {}
        for d in self._cuda_candidates():
            for f in need:
                if f not in found and (Path(d) / f).is_file():
                    found[f] = str(d)
            if len(found) == len(need):
                dirs = sorted(set(found.values()))
                cache.write_text(json.dumps(dirs), encoding="utf-8")
                self.log("Using CUDA 12 libraries already on this computer: " + "; ".join(dirs))
                return dirs
        return []

    @staticmethod
    def _covers(dirs: list[str], need) -> bool:
        return all(any((Path(d) / f).is_file() for d in dirs) for f in need)

    def _cuda_candidates(self):
        seen = set()

        def emit(p):
            p = str(p)
            if p and p not in seen and os.path.isdir(p):
                seen.add(p)
                return True
            return False

        for p in os.environ.get("PATH", "").split(os.pathsep):
            if emit(p):
                yield p
        for k, v in os.environ.items():
            if k.upper().startswith("CUDA_PATH") and v:
                for sub in ("bin", os.path.join("bin", "x64"), "lib64"):
                    if emit(os.path.join(v, sub)):
                        yield os.path.join(v, sub)
        if self.hw.os == "win32":
            pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            for b in sorted((pf / "NVIDIA GPU Computing Toolkit" / "CUDA").glob("v12*/bin")) + \
                    sorted((pf / "NVIDIA GPU Computing Toolkit" / "CUDA").glob("v12*/bin/x64")) + \
                    sorted((pf / "NVIDIA" / "CUDNN").glob("v9*/bin/12*")) + sorted((pf / "NVIDIA" / "CUDNN").glob("v9*/bin/12*/x64")):
                if emit(b):
                    yield str(b)
        for sp in self._site_packages():
            for b in sorted(sp.glob("nvidia/*/bin")) + sorted(sp.glob("nvidia/*/lib")):
                if emit(b):
                    yield str(b)

    def _site_packages(self):
        """Python environments that may hold nvidia-cublas-cu12 / nvidia-cudnn-cu12:
        installed Pythons, and virtual environments up to three folders deep on each drive."""
        home = Path.home()
        globs = []
        if self.hw.os == "win32":
            la, ra = Path(os.environ.get("LOCALAPPDATA", home)), Path(os.environ.get("APPDATA", home))
            globs += list(la.glob("Programs/Python/*/Lib/site-packages")) + list(la.glob("Python/*/Lib/site-packages"))
            globs += list(ra.glob("Python/*/site-packages"))
            roots = [Path(f"{c}:\\") for c in "CDEFGH" if Path(f"{c}:\\").exists()] + [home]
            sp_rel = Path("Lib") / "site-packages"
        else:
            globs += list(home.glob(".local/lib/python3*/site-packages"))
            roots = [home]
            sp_rel = None
        for g in globs:
            yield g
        skip = {"windows", "program files", "program files (x86)", "programdata", "$recycle.bin", "system volume information",
                "appdata", "node_modules", "library", "proc", "sys", "usr"}

        def walk(d: Path, depth: int):
            try:
                entries = list(os.scandir(d))
            except OSError:
                return
            for e in entries:
                try:
                    if not e.is_dir(follow_symlinks=False) or e.name.lower() in skip:
                        continue
                except OSError:
                    continue
                p = Path(e.path)
                if (p / "pyvenv.cfg").is_file():
                    if sp_rel:
                        yield p / sp_rel
                    else:
                        yield from p.glob("lib/python3*/site-packages")
                elif depth > 1 and not e.name.startswith("$"):
                    yield from walk(p, depth - 1)

        for r in roots:
            yield from walk(r, 3)

    def install_cuda(self) -> None:
        """Downloads NVIDIA's cuBLAS/cuDNN (CUDA 12) wheels from PyPI and keeps only the libraries.
        About 1.2 GB, once. Needed by the Whisper engine to run on the GPU."""
        import requests
        self.log("Installing NVIDIA CUDA libraries for the GPU (about 1.2 GB, one time) ...")
        plat = "win_amd64" if self.hw.os == "win32" else "manylinux"
        ext = (".dll",) if self.hw.os == "win32" else (".so",)
        dest = paths.cuda_dir()
        for w in self.m["cuda_wheels"]:
            info = requests.get(f"https://pypi.org/pypi/{w['name']}/json", timeout=60).json()
            versions = sorted((v for v in info["releases"] if v.startswith(w["major"]) and info["releases"][v]),
                              key=lambda v: [int(x) if x.isdigit() else 0 for x in v.split(".")], reverse=True)
            url = None
            for v in versions:
                files = [f for f in info["releases"][v] if f["filename"].endswith(".whl") and plat in f["filename"]
                         and ("x86_64" in f["filename"] or plat == "win_amd64")]
                if files:
                    url = files[0]["url"]
                    break
            if not url:
                raise ToolError(f"no {plat} wheel found for {w['name']}")
            whl = dest / "_dl" / url.rsplit("/", 1)[-1]
            whl = whl.with_suffix(".zip")
            download(url, whl, self.progress, w["name"])
            import zipfile
            with zipfile.ZipFile(whl) as z:
                for n in z.namelist():
                    base = n.rsplit("/", 1)[-1]
                    if base.endswith(ext) or (self.hw.os != "win32" and ".so." in base):
                        with z.open(n) as s, open(dest / base, "wb") as o:
                            shutil.copyfileobj(s, o)
            whl.unlink(missing_ok=True)
        (dest / ".complete").write_text("ok")
        self.log("CUDA libraries ready")

    # ------------------------------------------------------------------ models
    def model_repo(self, engine: str, model: str) -> str:
        return self.m["models"][engine][model]
