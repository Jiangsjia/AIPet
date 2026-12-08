"""在后台线程里跑耗时任务（调 AI 接口），避免界面卡住。"""
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal


class _Signals(QObject):
    done = Signal(object)
    failed = Signal(str)


class _Job(QRunnable):
    def __init__(self, fn, args):
        super().__init__()
        self.fn, self.args, self.signals = fn, args, _Signals()

    def run(self):
        try:
            self.signals.done.emit(self.fn(*self.args))
        except Exception as exc:  # noqa: BLE001
            self.signals.failed.emit(str(exc))


_jobs = set()


def run_async(fn, *args, on_done=None, on_fail=None):
    job = _Job(fn, args)
    _jobs.add(job)                      # 保持引用，防止信号对象被提前回收
    if on_done:
        job.signals.done.connect(on_done)
    if on_fail:
        job.signals.failed.connect(on_fail)
    job.signals.done.connect(lambda *_: _jobs.discard(job))
    job.signals.failed.connect(lambda *_: _jobs.discard(job))
    job.setAutoDelete(False)
    QThreadPool.globalInstance().start(job)
    return job
