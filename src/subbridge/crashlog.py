"""Keeps a record of what the app was doing, so a crash can be explained afterwards.

<install folder>\\logs (or the data folder when that is not writable) gets:
  subbridge.log  - every step the app logs, errors with their tracebacks, Qt warnings
  crash.log      - a low-level report if the process dies (faulthandler), with every thread's stack
A "running" marker tells the next start that the previous session did not close normally.
"""
from __future__ import annotations

import faulthandler
import sys
import threading
import time
import traceback
from pathlib import Path

from . import __version__, paths

_log = None
_crash = None
_dir: Path | None = None
MAX_BYTES = 2_000_000


def log_dir() -> Path:
    global _dir
    if _dir:
        return _dir
    cands = []
    inst = paths.install_dir()
    if inst:
        cands.append(inst / "logs")
    cands.append(paths.data_dir() / "logs")
    for c in cands:
        try:
            c.mkdir(parents=True, exist_ok=True)
            t = c / ".write_test"
            t.write_text("x")
            t.unlink()
            _dir = c
            return c
        except Exception:
            continue
    _dir = paths.data_dir()
    return _dir


def _rotate(p: Path) -> None:
    try:
        if p.exists() and p.stat().st_size > MAX_BYTES:
            old = p.with_suffix(p.suffix + ".old")
            old.unlink(missing_ok=True)
            p.replace(old)
    except Exception:
        pass


def write(msg: str) -> None:
    if _log:
        try:
            for line in str(msg).rstrip().splitlines() or [""]:
                _log.write(f"{time.strftime('%Y-%m-%d %H:%M:%S')}  {line}\n")
            _log.flush()
        except Exception:
            pass


def _excepthook(t, v, tb):
    write("UNCAUGHT ERROR:\n" + "".join(traceback.format_exception(t, v, tb)))


def _thread_hook(args):
    write(f"UNCAUGHT ERROR in thread {args.thread.name if args.thread else '?'}:\n" +
          "".join(traceback.format_exception(args.exc_type, args.exc_value, args.exc_traceback)))


def install() -> bool:
    """Starts logging. Returns True if the previous session ended without closing normally."""
    global _log, _crash
    d = log_dir()
    lp, cp = d / "subbridge.log", d / "crash.log"
    _rotate(lp)
    _rotate(cp)
    _log = open(lp, "a", encoding="utf-8", buffering=1)
    # a windowed program has no console: anything printed would otherwise be lost (or fail)
    if sys.stdout is None:
        sys.stdout = _log
    if sys.stderr is None:
        sys.stderr = _log
    _crash = open(cp, "a", encoding="utf-8")
    _crash.write(f"\n===== SubBridge {__version__} started {time.strftime('%Y-%m-%d %H:%M:%S')} =====\n")
    _crash.flush()
    faulthandler.enable(file=_crash, all_threads=True)
    sys.excepthook = _excepthook
    threading.excepthook = _thread_hook
    marker = d / "running"
    crashed = marker.exists()
    marker.write_text(str(time.time()))
    write(f"===== SubBridge {__version__} started ({sys.platform}) =====")
    if crashed:
        write("previous session did not close normally")
    return crashed


def install_qt() -> None:
    try:
        from PySide6.QtCore import QtMsgType, qInstallMessageHandler

        def handler(mode, ctx, msg):
            if mode in (QtMsgType.QtWarningMsg, QtMsgType.QtCriticalMsg, QtMsgType.QtFatalMsg):
                write(f"Qt {mode.name}: {msg}")
        qInstallMessageHandler(handler)
    except Exception:
        pass


def closed_normally() -> None:
    write("closed normally")
    try:
        (log_dir() / "running").unlink(missing_ok=True)
    except Exception:
        pass
