from __future__ import annotations

import logging
import pathlib
import sys
import threading

import pytest
from PySide6.QtCore import QEventLoop, QTimer
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from perutzms_overseer import config
from perutzms_overseer.gui.error_reporting import install_excepthook

LOG_PATH = pathlib.Path("logs") / "overseer.log"


def raise_error() -> None:
    raise RuntimeError("bug")


def call_excepthook() -> None:
    try:
        raise_error()
    except RuntimeError as error:
        sys.excepthook(type(error), error, error.__traceback__)


@pytest.fixture
def parent(qapp: QApplication, monkeypatch: pytest.MonkeyPatch) -> QWidget:
    monkeypatch.setattr(sys, "excepthook", sys.excepthook)
    monkeypatch.setattr(config, "get_log_path", lambda: LOG_PATH)
    widget = QWidget()
    install_excepthook(widget)
    return widget


@pytest.mark.unit
class TestInstallExcepthook:
    def test_errors_in_slots_are_logged_and_open_one_dialog(
        self, parent: QWidget, caplog: pytest.LogCaptureFixture
    ):
        loop = QEventLoop()
        for slot in (raise_error, raise_error, loop.quit):
            QTimer.singleShot(0, slot)
        loop.exec()

        assert [record.exc_info[0] for record in caplog.records if record.exc_info] == [
            RuntimeError
        ] * 2
        [box] = parent.findChildren(QMessageBox)
        assert "bug" in box.text()
        assert str(LOG_PATH) in box.text()

    def test_error_before_the_event_loop_starts_waits_for_the_user(
        self, parent: QWidget, monkeypatch: pytest.MonkeyPatch
    ):
        waited = []
        monkeypatch.setattr(QMessageBox, "exec", lambda box: waited.append(box.text()))

        call_excepthook()

        assert len(waited) == 1

    def test_error_in_another_thread_is_only_logged(
        self, parent: QWidget, caplog: pytest.LogCaptureFixture
    ):
        with caplog.at_level(logging.ERROR):
            thread = threading.Thread(target=call_excepthook)
            thread.start()
            thread.join()

        assert len(caplog.records) == 1
        assert parent.findChildren(QMessageBox) == []
