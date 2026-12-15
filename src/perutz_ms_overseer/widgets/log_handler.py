import logging

from PySide6.QtCore import QObject, Signal


class _LogSignals(QObject):
    record_received = Signal(logging.LogRecord)


class QtLogHandler(logging.Handler):
    """Logging handler that routes records to a Qt signal.

    Using a Signal bridge makes this safe to call from non-GUI threads,
    since Qt signals are thread-safe.
    """

    def __init__(self):
        super().__init__()
        self.signals = _LogSignals()

    def emit(self, record: logging.LogRecord) -> None:
        self.signals.record_received.emit(record)
