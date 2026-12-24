from __future__ import annotations

import threading
import time
from collections.abc import Callable

import pytest
from PySide6.QtCore import QObject
from PySide6.QtWidgets import QApplication

from perutzms_overseer.widgets.worker import run_in_background


@pytest.mark.unit
class TestRunInBackground:
    @pytest.mark.parametrize("fails", [False, True])
    def test_callbacks_run_in_the_gui_thread_with_little_progress(
        self, qapp: QApplication, fails: bool
    ):
        size = 5 * 1024**3
        error = ValueError("failed")
        task_threads: list[int] = []
        calls: list[tuple[str, object, int]] = []

        def work(report_progress: Callable[[str, int, int], None]) -> str:
            task_threads.append(threading.get_ident())
            for done in (0, 1, 2, 3, size):
                report_progress("Copying", done, size)
            if fails:
                raise error
            return "result"

        parent = QObject()
        run_in_background(
            parent,
            work,
            lambda result: calls.append(("success", result, threading.get_ident())),
            lambda error: calls.append(("failure", error, threading.get_ident())),
            lambda *progress: calls.append(
                ("progress", progress, threading.get_ident())
            ),
        )
        deadline = time.monotonic() + 10
        while not calls or calls[-1][0] == "progress":
            assert time.monotonic() < deadline
            qapp.processEvents()

        gui_thread = threading.get_ident()
        assert task_threads != [gui_thread]
        assert calls == [
            ("progress", ("Copying", 0, size), gui_thread),
            ("progress", ("Copying", size, size), gui_thread),
            ("failure", error, gui_thread)
            if fails
            else ("success", "result", gui_thread),
        ]
