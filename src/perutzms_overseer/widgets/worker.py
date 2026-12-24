"""Running slow functions outside the GUI thread."""

from __future__ import annotations

import time
from collections.abc import Callable

import shiboken6
from PySide6.QtCore import QObject, QRunnable, QThreadPool, Signal

_PROGRESS_INTERVAL_SECONDS = 0.2


def run_in_background[T](
    parent: QObject,
    function: Callable[[Callable[[str, int, int], None]], T],
    on_success: Callable[[T], None],
    on_failure: Callable[[Exception], None],
    on_progress: Callable[[str, int, int], None],
) -> None:
    """Run a function in Qt's global thread pool and report its progress and outcome.

    The callbacks run in the GUI thread. If the parent is deleted before the function
    has finished, the outcome is dropped.

    Args:
        parent: Object in the GUI thread that owns the task until it has finished.
        function: The function to run. Its argument is a function that it can call with
            the name of the current stage, the amount done and the total amount of this
            stage. These calls can be frequent, because only a few per second are passed
            on to `on_progress`.
        on_success: Called with the result of the function.
        on_failure: Called with the exception that the function raised.
        on_progress: Called with the progress that the function reports.
    """
    signals = _Signals(parent)
    signals.progressed.connect(on_progress)
    signals.succeeded.connect(on_success)
    signals.failed.connect(on_failure)
    signals.succeeded.connect(signals.deleteLater)
    signals.failed.connect(signals.deleteLater)
    QThreadPool.globalInstance().start(_Task(function, signals))


class _Signals(QObject):
    # Not int, because Qt limits it to 32 bits, which is too small for file sizes
    progressed = Signal(str, object, object)
    succeeded = Signal(object)
    failed = Signal(object)


class _Task(QRunnable):
    def __init__(
        self,
        function: Callable[[Callable[[str, int, int], None]], object],
        signals: _Signals,
    ) -> None:
        super().__init__()
        self._function = function
        self._signals = signals
        self._last_stage: str | None = None
        self._last_report_time = 0.0

    def run(self) -> None:
        try:
            result = self._function(self._report_progress)
        except Exception as error:
            succeeded, outcome = False, error
        else:
            succeeded, outcome = True, result
        if shiboken6.isValid(self._signals):
            signals = self._signals
            (signals.succeeded if succeeded else signals.failed).emit(outcome)

    def _report_progress(self, stage: str, done: int, total: int) -> None:
        """Pass on the start and the end of a stage, and a few steps between them."""
        now = time.monotonic()
        is_due = now - self._last_report_time >= _PROGRESS_INTERVAL_SECONDS
        if not (is_due or stage != self._last_stage or done == total):
            return
        self._last_stage, self._last_report_time = stage, now
        if shiboken6.isValid(self._signals):
            self._signals.progressed.emit(stage, done, total)
