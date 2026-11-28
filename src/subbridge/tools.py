"""Prerequisites: found once on this computer, or downloaded once into SubBridge's own folder.

First run ("setup"): the whole computer is searched one time for ffmpeg/ffprobe, yt-dlp, deno, CUDA 12 libraries
and Whisper models. Whatever is found is remembered in registry.json and used from where it is; only what is
missing is downloaded. After setup nothing is installed again (yt-dlp is only updated when a link fails)."""
from __future__ import annotations

import json
import os
import shutil
import sys
import time
from dataclasses import dataclass
from pathlib import Path

from . import paths
from .hardware import Hardware, detect
from .util import Log, Progress, download, extract, run_quiet


def manifest() -> dict:
    return json.loads(paths.resource("tools.json").read_text(encoding="utf-8"))


class ToolError(RuntimeError):
    pass


# folders never worth searching
SKIP_DIRS = {"windows", "$recycle.bin", "system volume information", "programdata", "recovery", "perflogs",
             "node_modules", ".git", ".svn", "__pycache__", "winsxs", "windowsapps", "proc", "sys", "dev", "snap",
             "library", "system", "private", "volumes", "cores", "applications"}
MODEL_NAMES = ("large-v3-turbo", "large-v3", "medium", "small")
SEARCH_SECONDS = 180          # upper bound for the one-time disk search


@dataclass
class Item:
    key: str          # ffmpeg | yt-dlp | deno | cuda | model
    label: str
    found: str        # where it is ("" = missing)
    size: str         # download size if missing
    needed: bool


class Tools:
    def __init__(self, log: Log = None, progress: Progress = None, hw: Hardware | None = None):
        self.log = log or (lambda s: None)
        self.progress = progress or (lambda f, s: None)
        self.hw = hw or detect()
        self.dir = paths.tools_dir()
        self.m = manifest()
        self.reg_file = paths.data_dir() / "registry.json"
        self.reg = self._load_reg()

    # ================================================================== registry
    def _load_reg(self) -> dict:
        try:
            return json.loads(self.reg_file.read_text(encoding="utf-8"))
        except Exception:
            return {"setup_done": False, "models": {}}

    def _save_reg(self) -> None:
        self.reg_file.write_text(json.dumps(self.reg, ensure_ascii=False, indent=1), encoding="utf-8")

    @property
    def setup_done(self) -> bool:
        return bool(self.reg.get("setup_done"))

    def reset(self) -> None:
        """Forget what was found (Settings -> check prerequisites again)."""
        self.reg = {"setup_done": False, "models": {}}
        self._save_reg()

    def _get(self, key: str) -> str:
        p = self.reg.get(key) or ""
        if p and Path(p).exists():
            return p
        local = self.dir / paths.exe(key)
        if local.exists():
            return str(local)
        return ""

    # ================================================================== paths used by the app
    def ffmpeg(self) -> str:
        return self._need("ffmpeg")

    def ffprobe(self) -> str:
        return self._need("ffprobe")

    def ytdlp(self) -> str:
        return self._need("yt-dlp")

    def deno(self) -> str:
        return self._get("deno")

    def _need(self, key: str) -> str:
        p = self._get(key)
        if p:
            return p
        # something was moved or deleted since setup: look again just for this one
        self.log(f"{key} is no longer where it was; setting it up again")
        self.setup(only={"ffmpeg": "ffmpeg", "ffprobe": "ffmpeg"}.get(key, key))
        p = self._get(key)
        if not p:
            raise ToolError(f"{key} is not available")
        return p

    def env(self) -> dict:
        """Environment for child processes: the folders of our tools first on PATH."""
        e = os.environ.copy()
        dirs = [str(self.dir)] + [str(Path(self.reg[k]).parent) for k in ("deno", "ffmpeg", "yt-dlp") if self.reg.get(k)]
        e["PATH"] = os.pathsep.join(dict.fromkeys(dirs)) + os.pathsep + e.get("PATH", "")
        e["PYTHONIOENCODING"] = "utf-8"
        return e

    def cuda_lib_dirs(self) -> list[str]:
        dirs = [d for d in self.reg.get("cuda_dirs", []) if Path(d).is_dir()]
        return dirs

    def cuda_ready(self) -> bool:
        return bool(self.cuda_lib_dirs())

    def needs_cuda(self) -> bool:
        return bool(self.hw.nvidia) and self.hw.os in ("win32", "linux")

    def model_path(self, engine: str, model: str) -> str:
        p = self.reg.get("models", {}).get(f"{engine}/{model}", "")
        return p if p and (Path(p) / "model.bin").is_file() else ""

    def model_repo(self, engine: str, model: str) -> str:
        return self.m["models"][engine][model]

    # ================================================================== checks
    def ffmpeg_ok(self, ffmpeg: str, ffprobe: str = "") -> tuple[bool, bool]:
        """(works, has libass for burned-in subtitles)"""
        try:
            r = run_quiet([ffmpeg, "-hide_banner", "-filters"], timeout=30)
            if r.returncode != 0:
                return False, False
            if ffprobe and run_quiet([ffprobe, "-version"], timeout=30).returncode != 0:
                return False, False
            return True, " subtitles " in r.stdout
        except Exception:
            return False, False

    # ================================================================== one-time search
    def discover(self) -> None:
        """Searches the computer once for everything SubBridge can reuse."""
        self.log("Searching this computer for tools and models (one time) ...")
        self.progress(-1, "searching")
        ff_cands: list[Path] = []
        ytdlp = deno = ""
        venvs: list[Path] = []
        models: dict[str, str] = {}
        exe = paths.exe

        def consider_model(d: Path):
            if not (d / "model.bin").is_file() or not (d / "config.json").is_file():
                return
            try:
                if (d / "model.bin").stat().st_size < 50_000_000:
                    return
            except OSError:
                return
            parts = [x for x in d.parts if "whisper" in x.lower()]
            low = (parts[-1] if parts else d.name).lower().replace("_", "-")
            if low.endswith(".en") or ".en-" in low or "distil" in low:
                return                        # English-only or distilled: not for general use
            for name in MODEL_NAMES:
                if name in low and f"faster-whisper/{name}" not in models:
                    models[f"faster-whisper/{name}"] = str(d)
                    break

        # 1) quick places: PATH, standard caches, our own folder
        for p in os.environ.get("PATH", "").split(os.pathsep):
            if p and (Path(p) / exe("ffmpeg")).is_file():
                ff_cands.append(Path(p))
            if p and not ytdlp and (Path(p) / exe("yt-dlp")).is_file():
                ytdlp = str(Path(p) / exe("yt-dlp"))
            if p and not deno and (Path(p) / exe("deno")).is_file():
                deno = str(Path(p) / exe("deno"))
        for d in (self.dir,):
            if (d / exe("ffmpeg")).is_file():
                ff_cands.insert(0, d)
        hf_roots = [paths.models_dir(), Path.home() / ".cache" / "huggingface" / "hub"]
        if os.environ.get("HF_HOME"):
            hf_roots.append(Path(os.environ["HF_HOME"]) / "hub")
        for root in hf_roots:
            for snap in root.glob("models--*/snapshots/*"):
                consider_model(snap)
            for d in root.glob("*"):
                consider_model(d)

        # 2) the whole disk, once, folders only, time-limited
        t_end = time.time() + SEARCH_SECONDS
        roots = self._roots()
        seen = 0

        def walk(d: Path, depth: int):
            nonlocal ytdlp, deno, seen
            if time.time() > t_end:
                return
            try:
                entries = list(os.scandir(d))
            except OSError:
                return
            names = {e.name.lower() for e in entries}
            if exe("ffmpeg").lower() in names and exe("ffprobe").lower() in names:
                ff_cands.append(d)
            if not ytdlp and exe("yt-dlp").lower() in names:
                ytdlp = str(d / exe("yt-dlp"))
            if not deno and exe("deno").lower() in names:
                deno = str(d / exe("deno"))
            if "pyvenv.cfg" in names:
                venvs.append(d)
            if "model.bin" in names:
                consider_model(d)
            seen += 1
            if seen % 500 == 0:
                self.progress(-1, f"searching… {d}"[:90])
            if depth <= 0:
                return
            for e in entries:
                try:
                    if e.is_dir(follow_symlinks=False) and e.name.lower() not in SKIP_DIRS and not e.name.startswith("$"):
                        walk(Path(e.path), depth - 1)
                except OSError:
                    pass

        for r in roots:
            walk(r, 9)

        # ffmpeg: prefer one with libass
        best = ("", "", False)
        for d in dict.fromkeys(ff_cands):
            f, p = d / exe("ffmpeg"), d / exe("ffprobe")
            if not p.is_file():
                w = shutil.which("ffprobe")
                if not w:
                    continue
                p = Path(w)
            ok, ass = self.ffmpeg_ok(str(f), str(p))
            if ok and (ass or not best[0]):
                best = (str(f), str(p), ass)
                if ass:
                    break
        if best[0] and best[2]:
            self.reg["ffmpeg"], self.reg["ffprobe"] = best[0], best[1]
        if ytdlp:
            self.reg["yt-dlp"] = ytdlp
        if deno:
            self.reg["deno"] = deno
        if self.needs_cuda():
            cuda = self._find_cuda12(venvs)
            if cuda:
                self.reg["cuda_dirs"] = cuda
        self.reg.setdefault("models", {}).update({k: v for k, v in models.items()
                                                  if not self.model_path(*k.split("/"))})
        self.reg["searched"] = time.strftime("%Y-%m-%d %H:%M")
        self._save_reg()
        for k in ("ffmpeg", "yt-dlp", "deno"):
            self.log(f"  {k}: {self.reg.get(k) or 'not found'}")
        if self.needs_cuda():
            self.log("  CUDA 12: " + ("; ".join(self.reg.get('cuda_dirs', [])) or "not found"))
        for k, v in self.reg.get("models", {}).items():
            self.log(f"  model {k}: {v}")

    def _roots(self) -> list[Path]:
        if self.hw.os == "win32":
            drives = [Path(f"{c}:\\") for c in "CDEFGHIJKLMNOPQRSTUVWXYZ" if os.path.exists(f"{c}:\\")]
            home = Path.home()
            # the home folder first (cache, projects), then the drives
            return [home] + drives
        return [Path.home()]

    CUDA12_FILES = {"win32": ("cublas64_12.dll", "cublasLt64_12.dll", "cudnn64_9.dll"),
                    "linux": ("libcublas.so.12", "libcublasLt.so.12", "libcudnn.so.9")}

    def _find_cuda12(self, venvs: list[Path]) -> list[str]:
        need = self.CUDA12_FILES.get(self.hw.os, ())
        cands: list[Path] = [Path(p) for p in os.environ.get("PATH", "").split(os.pathsep) if p]
        for k, v in os.environ.items():
            if k.upper().startswith("CUDA_PATH") and v:
                cands += [Path(v) / "bin", Path(v) / "bin" / "x64", Path(v) / "lib64"]
        if self.hw.os == "win32":
            pf = Path(os.environ.get("ProgramFiles", r"C:\Program Files"))
            cands += sorted((pf / "NVIDIA GPU Computing Toolkit" / "CUDA").glob("v12*/bin"))
            cands += sorted((pf / "NVIDIA GPU Computing Toolkit" / "CUDA").glob("v12*/bin/x64"))
            cands += sorted((pf / "NVIDIA" / "CUDNN").glob("v9*/bin/12*"))
            cands += sorted((pf / "NVIDIA" / "CUDNN").glob("v9*/bin/12*/x64"))
            la, ra = Path(os.environ.get("LOCALAPPDATA", Path.home())), Path(os.environ.get("APPDATA", Path.home()))
            sps = list(la.glob("Programs/Python/*/Lib/site-packages")) + list(la.glob("Python/*/Lib/site-packages")) + \
                list(ra.glob("Python/*/site-packages")) + [v / "Lib" / "site-packages" for v in venvs]
        else:
            sps = list(Path.home().glob(".local/lib/python3*/site-packages"))
            for v in venvs:
                sps += list(v.glob("lib/python3*/site-packages"))
        cands.append(paths.cuda_dir())
        for sp in sps:
            cands += sorted(sp.glob("nvidia/*/bin")) + sorted(sp.glob("nvidia/*/lib"))
        found: dict[str, str] = {}
        for d in dict.fromkeys(cands):
            for f in need:
                if f not in found and (d / f).is_file():
                    found[f] = str(d)
            if len(found) == len(need):
                return sorted(set(found.values()))
        return []

    # ================================================================== plan + setup
    def default_model(self) -> str:
        return self.hw.default_model()

    def plan(self, model: str = "") -> list[Item]:
        model = model if model and model != "auto" else self.default_model()
        items = [
            Item("ffmpeg", "ffmpeg + ffprobe", self.reg.get("ffmpeg", ""), "~150 MB", True),
            Item("yt-dlp", "yt-dlp (links)", self.reg.get("yt-dlp", ""), "~20 MB", True),
            Item("deno", "deno (YouTube links)", self.reg.get("deno", ""), "~100 MB", True),
        ]
        if self.needs_cuda():
            items.append(Item("cuda", f"NVIDIA CUDA 12 ({self.hw.nvidia})", "; ".join(self.cuda_lib_dirs()), "~1.2 GB", True))
        size = {"large-v3": "~3 GB", "large-v3-turbo": "~1.6 GB", "medium": "~1.5 GB", "small": "~0.5 GB"}.get(model, "")
        items.append(Item("model", f"Whisper {model}", self.model_path("faster-whisper", model), size, True))
        return items

    def setup(self, model: str = "", only: str = "") -> None:
        """Searches once (if not done yet) and downloads only what is missing."""
        if not self.reg.get("searched"):
            self.discover()
        model = model if model and model != "auto" else self.default_model()
        for it in self.plan(model):
            if only and it.key != only:
                continue
            if it.found and (it.key != "ffmpeg" or self._get("ffmpeg")):
                continue
            {"ffmpeg": self.install_ffmpeg, "yt-dlp": self.install_ytdlp, "deno": self.install_deno,
             "cuda": self.install_cuda, "model": lambda: self.install_model(model)}[it.key]()
        if not only:
            self.reg["setup_done"] = True
        self._save_reg()
        self.log("All prerequisites are ready")

    # ================================================================== downloads (only what is missing)
    def install_ffmpeg(self) -> None:
        self.log("Downloading ffmpeg ...")
        for it in self.m["ffmpeg"][self.hw.os]:
            arc = self.dir / "_dl" / (it.get("archive") or it["url"].rsplit("/", 1)[-1])
            download(it["url"], arc, self.progress, "ffmpeg")
            extract(arc, self.dir, it["files"])
            arc.unlink(missing_ok=True)
        f, p = self.dir / paths.exe("ffmpeg"), self.dir / paths.exe("ffprobe")
        ok, ass = self.ffmpeg_ok(str(f), str(p))
        if not ok:
            raise ToolError("ffmpeg was downloaded but does not run")
        self.reg["ffmpeg"], self.reg["ffprobe"] = str(f), str(p)
        self._save_reg()

    def install_ytdlp(self) -> None:
        self.log("Downloading yt-dlp ...")
        p = self.dir / paths.exe("yt-dlp")
        download(self.m["yt-dlp"][self.hw.os], p, self.progress, "yt-dlp")
        if sys.platform != "win32":
            p.chmod(0o755)
        self.reg["yt-dlp"] = str(p)
        self._save_reg()

    def update_ytdlp(self) -> bool:
        """Called only when a link could not be read: YouTube changes often and yt-dlp follows."""
        y = self.reg.get("yt-dlp")
        if not y:
            return False
        try:
            self.log("Updating yt-dlp and trying again ...")
            r = run_quiet([y, "-U"], timeout=300, env=self.env())
            out = (r.stdout + r.stderr).strip().splitlines()
            self.log("yt-dlp: " + (out[-1] if out else "checked"))
            return r.returncode == 0
        except Exception as e:
            self.log(f"yt-dlp update failed: {e}")
            return False

    def install_deno(self) -> None:
        url = self.m["deno"].get(f"{self.hw.os}-{self.hw.arch}")
        if not url:
            return
        self.log("Downloading deno (JavaScript runtime that yt-dlp needs for YouTube) ...")
        arc = self.dir / "_dl" / "deno.zip"
        download(url, arc, self.progress, "deno")
        extract(arc, self.dir, [paths.exe("deno")])
        arc.unlink(missing_ok=True)
        self.reg["deno"] = str(self.dir / paths.exe("deno"))
        self._save_reg()

    def install_cuda(self) -> None:
        """NVIDIA's cuBLAS/cuDNN for CUDA 12 from PyPI; only the libraries are kept (~1.2 GB)."""
        import requests
        import zipfile
        self.log("Downloading NVIDIA CUDA 12 libraries for the GPU (about 1.2 GB) ...")
        plat = "win_amd64" if self.hw.os == "win32" else "manylinux"
        ext = ".dll" if self.hw.os == "win32" else ".so"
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
                raise ToolError(f"no {plat} package found for {w['name']}")
            whl = dest / "_dl" / (url.rsplit("/", 1)[-1] + ".zip")
            download(url, whl, self.progress, w["name"])
            with zipfile.ZipFile(whl) as z:
                for n in z.namelist():
                    base = n.rsplit("/", 1)[-1]
                    if base.endswith(ext) or (self.hw.os != "win32" and ".so." in base):
                        with z.open(n) as s, open(dest / base, "wb") as o:
                            shutil.copyfileobj(s, o)
            whl.unlink(missing_ok=True)
        self.reg["cuda_dirs"] = [str(dest)]
        self._save_reg()

    def install_model(self, model: str) -> str:
        from faster_whisper import download_model
        repo = self.model_repo("faster-whisper", model)
        self.log(f"Downloading the Whisper {model} model (one time) ...")
        self.progress(-1, f"Whisper {model}")
        path = download_model(repo, cache_dir=str(paths.models_dir()))
        self.reg.setdefault("models", {})[f"faster-whisper/{model}"] = str(path)
        self._save_reg()
        return str(path)
