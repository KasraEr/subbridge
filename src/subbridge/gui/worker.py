"""Runs long tasks off the interface thread; callbacks always run back on the interface thread."""
from __future__ import annotations

import threading
import traceback

from PySide6.QtCore import QObject, QThread, Signal, Slot


class Worker(QObject):
    log = Signal(str)
    progress = Signal(float, str)
    done = Signal(object)
    failed = Signal(str)

    def __init__(self, fn, *args):
        super().__init__()
        self.fn, self.args = fn, args
        self.cancel = threading.Event()

    @Slot()
    def run(self):
        try:
            res = self.fn(*self.args, log=self.log.emit, progress=lambda f, s: self.progress.emit(float(f), s),
                          cancel=self.cancel)
            self.done.emit(res)
        except BaseException as e:      # noqa: BLE001 - report everything, never let the thread die silently
            tb = traceback.format_exc()
            from .. import crashlog
            crashlog.write("task failed:\n" + tb)
            self.log.emit(tb)
            self.failed.emit(str(e) or e.__class__.__name__)


class Relay(QObject):
    """Lives on the interface thread, so signals from the worker reach these slots as queued calls."""

    def __init__(self, parent, on_done, on_fail, on_log, on_progress):
        super().__init__(parent)
        self.cb = (on_done, on_fail, on_log, on_progress)

    @Slot(object)
    def done(self, r):
        if self.cb[0]:
            self.cb[0](r)

    @Slot(str)
    def failed(self, m):
        if self.cb[1]:
            self.cb[1](m)

    @Slot(str)
    def log(self, s):
        if self.cb[2]:
            self.cb[2](s)

    @Slot(float, str)
    def progress(self, f, s):
        if self.cb[3]:
            self.cb[3](f, s)


def start(parent, fn, *args, on_done=None, on_fail=None, on_log=None, on_progress=None) -> Worker:
    th = QThread(parent)
    w = Worker(fn, *args)
    relay = Relay(parent, on_done, on_fail, on_log, on_progress)
    w.moveToThread(th)
    th.started.connect(w.run)
    w.log.connect(relay.log)
    w.progress.connect(relay.progress)
    w.done.connect(relay.done)
    w.failed.connect(relay.failed)
    w.done.connect(th.quit)
    w.failed.connect(th.quit)
    th.finished.connect(th.deleteLater)
    w._thread, w._relay = th, relay           # keep references alive
    parent._workers = [x for x in getattr(parent, "_workers", []) if x._thread is not None] + [w]
    th.start()
    return w
