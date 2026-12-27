"""M35-A1 regression coverage for desktop worker shutdown ownership."""

import os
os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")

import threading

from PySide6.QtCore import QThreadPool
from PySide6.QtWidgets import QApplication

from reawarp.ui.main_window import MainWindow
from reawarp.ui.workers import CancellableRenderWorker


WORKER_ATTRIBUTES = (
    "_worker",
    "_export_worker",
    "_vocal_worker",
    "_m44_auto_worker",
    "_performance_worker",
    "_generator_development_worker",
    "_generator_preview_worker",
    "_variation_batch_worker",
    "_variation_compare_worker",
    "_m32_worker",
    "_m33_print_worker",
    "_phrase_batch_worker",
    "_phrase_audition_worker",
    "_phrase_compare_worker",
    "_sound_object_worker",
    "_fx_worker",
    "_fx_variation_worker",
)


def _app():
    return QApplication.instance() or QApplication([])


class _FakeWorker:
    def __init__(self):
        self.cancel_count = 0

    def cancel(self):
        self.cancel_count += 1


def test_close_stops_autostart_timer_and_cancels_every_owned_worker():
    _app()
    window = MainWindow()
    assert window._library_index_timer.isActive()

    workers = {}
    for name in WORKER_ATTRIBUTES:
        worker = _FakeWorker()
        workers[name] = worker
        setattr(window, name, worker)

    window.close()

    assert not window._library_index_timer.isActive()
    assert all(worker.cancel_count >= 1 for worker in workers.values())
    assert all(getattr(window, name) is None for name in WORKER_ATTRIBUTES)


def test_close_cancels_active_phrase_worker_and_drains_thread_pool():
    _app()
    window = MainWindow()
    started = threading.Event()
    cancellation_observed = threading.Event()

    def operation(cancel_event):
        started.set()
        if not cancel_event.wait(timeout=5.0):
            raise AssertionError("window shutdown did not cancel active work")
        cancellation_observed.set()
        raise RuntimeError("cancelled by window shutdown")

    worker = CancellableRenderWorker(operation)
    window._phrase_audition_worker = worker
    pool = QThreadPool.globalInstance()
    pool.start(worker)

    assert started.wait(timeout=2.0)
    window.close()

    assert worker.cancel_event.is_set()
    assert cancellation_observed.is_set()
    assert pool.activeThreadCount() == 0
