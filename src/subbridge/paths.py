"""Where SubBridge keeps its tools, models, settings and jobs."""
import os
import sys
from pathlib import Path

from . import APP_NAME


def data_dir() -> Path:
    if sys.platform == "win32":
        base = Path(os.environ.get("LOCALAPPDATA") or Path.home() / "AppData" / "Local")
    elif sys.platform == "darwin":
        base = Path.home() / "Library" / "Application Support"
    else:
        base = Path(os.environ.get("XDG_DATA_HOME") or Path.home() / ".local" / "share")
    d = base / APP_NAME
    d.mkdir(parents=True, exist_ok=True)
    return d


def sub(name: str) -> Path:
    d = data_dir() / name
    d.mkdir(parents=True, exist_ok=True)
    return d


def tools_dir() -> Path:
    return sub("tools")


def models_dir() -> Path:
    return sub("models")


def cuda_dir() -> Path:
    return sub("cuda")


def logs_dir() -> Path:
    return sub("logs")


def settings_path() -> Path:
    return data_dir() / "settings.json"


def install_dir() -> Path | None:
    """Folder of the installed program (only for the packaged app)."""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return None


def _writable(d: Path) -> bool:
    try:
        d.mkdir(parents=True, exist_ok=True)
        t = d / ".write_test"
        t.write_text("x")
        t.unlink()
        return True
    except OSError:
        return False


def default_jobs_dir() -> Path:
    """Videos are kept next to the program (<install folder>\\Videos); if that folder is not writable
    (e.g. installed under Program Files), in the user's Videos folder."""
    inst = install_dir()
    if inst and _writable(inst / "Videos"):
        return inst / "Videos"
    videos = Path.home() / ("Movies" if sys.platform == "darwin" else "Videos")
    return (videos if videos.exists() else Path.home()) / APP_NAME


def resource(*parts: str) -> Path:
    """Files shipped inside the package (works from source and from a PyInstaller bundle)."""
    return Path(__file__).resolve().parent.joinpath("resources", *parts)


def exe(name: str) -> str:
    return name + (".exe" if sys.platform == "win32" else "")
