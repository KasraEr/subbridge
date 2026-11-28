"""Runs long tasks off the interface thread."""
from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import QObject, QThread, Signal


class Worker(QObject):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.cancel = threading.Event()

    def run(self):
        try:
            res = self.fn(*self.args, log=self.log.emit, progress=lambda f, s: self.progress.emit(float(f), s),
                          cancel=self.cancel)
            self.done.emit(res)
        except Exception as e:
            self.log.emit(traceback.format_exc())
            self.failed.emit(str(e))


def start(parent, fn, *args, on_done=None, on_fail=None, on_log=None, on_progress=None) -> Worker:
    th = QThread(parent)
    w = Worker(fn, *args)
    w.moveToThread(th)
    th.started.connect(w.run)
    if on_log:
        w.log.connect(on_log)
    if on_progress:
        w.progress.connect(on_progress)
    if on_done:
        w.done.connect(on_done)
    if on_fail:
        w.failed.connect(on_fail)
    w.done.connect(th.quit)
    w.failed.connect(th.quit)
    th.finished.connect(th.deleteLater)
    w._thread = th           # keep references alive
    parent._workers = getattr(parent, "_workers", []) + [w]
    th.start()
    return w
