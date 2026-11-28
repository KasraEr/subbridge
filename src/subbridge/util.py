"""Small helpers: subprocess without console windows, downloads with progress."""
from __future__ import annotations

import os
import shutil
import subprocess
import sys
import tarfile
import time
import zipfile
from pathlib import Path
from typing import Callable, Optional

Progress = Optional[Callable[[float, str], None]]   # (fraction 0..1 or -1 for unknown, message)
Log = Optional[Callable[[str], None]]

NO_WINDOW = 0x08000000 if sys.platform == "win32" else 0


def run_quiet(cmd, timeout=None, env=None, cwd=None, check=False) -> subprocess.CompletedProcess:
    return subprocess.run([str(c) for c in cmd], capture_output=True, text=True, encoding="utf-8", errors="replace",
                          timeout=timeout, env=env, cwd=cwd, check=check, creationflags=NO_WINDOW)


def popen(cmd, env=None, cwd=None) -> subprocess.Popen:
    return subprocess.Popen([str(c) for c in cmd], stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True,
                            encoding="utf-8", errors="replace", env=env, cwd=cwd, creationflags=NO_WINDOW, bufsize=1)


def download(url: str, dest: Path, progress: Progress = None, label: str = "", tries: int = 3) -> Path:
    import requests
    dest.parent.mkdir(parents=True, exist_ok=True)
    tmp = dest.with_suffix(dest.suffix + ".part")
    last_err = None
    for attempt in range(tries):
        try:
            with requests.get(url, stream=True, timeout=60, headers={"User-Agent": "SubBridge"}) as r:
                r.raise_for_status()
                total = int(r.headers.get("content-length") or 0)
                done, t0 = 0, time.time()
                with open(tmp, "wb") as f:
                    for chunk in r.iter_content(1 << 20):
                        f.write(chunk)
                        done += len(chunk)
                        if progress and time.time() - t0 > 0.3:
                            t0 = time.time()
                            mb = f"{done / 1e6:.0f}" + (f" / {total / 1e6:.0f} MB" if total else " MB")
                            progress(done / total if total else -1, f"{label} {mb}")
            tmp.replace(dest)
            return dest
        except Exception as e:  # network hiccups are common: retry
            last_err = e
            time.sleep(2 * (attempt + 1))
    raise RuntimeError(f"download failed: {url} ({last_err})")


def extract(archive: Path, dest: Path, members: list[str] | None = None) -> list[Path]:
    """Extracts an archive; with members, only files whose path ends with one of them (flattened into dest)."""
    dest.mkdir(parents=True, exist_ok=True)
    out = []
    name = archive.name.lower()
    if name.endswith(".zip"):
        with zipfile.ZipFile(archive) as z:
            for info in z.infolist():
                if info.is_dir():
                    continue
                if members and not any(info.filename.replace("\\", "/").endswith(m) for m in members):
                    continue
                target = dest / (Path(info.filename).name if members else info.filename)
                target.parent.mkdir(parents=True, exist_ok=True)
                with z.open(info) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                out.append(target)
    else:
        with tarfile.open(archive) as t:
            for m in t.getmembers():
                if not m.isfile():
                    continue
                if members and not any(m.name.endswith(x) for x in members):
                    continue
                target = dest / (Path(m.name).name if members else m.name)
                target.parent.mkdir(parents=True, exist_ok=True)
                with t.extractfile(m) as src, open(target, "wb") as dst:
                    shutil.copyfileobj(src, dst)
                out.append(target)
    for p in out:
        if sys.platform != "win32" and (p.suffix == "" or p.name in ("ffmpeg", "ffprobe", "deno")):
            p.chmod(0o755)
    return out


def safe_name(name: str, limit: int = 60) -> str:
    import re
    name = re.sub(r'[<>:"/\\|?*\x00-\x1f]', " ", name)
    name = re.sub(r"\s+", " ", name).strip().rstrip(".")
    return name[:limit].strip() or "video"
