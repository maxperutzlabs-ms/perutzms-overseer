from __future__ import annotations

import os
from collections.abc import Iterator

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog, QMessageBox

_MODAL_CALLS = {
    QMessageBox: (
        "exec",
        "about",
        "aboutQt",
        "critical",
        "information",
        "question",
        "warning",
    ),
    QFileDialog: (
        "exec",
        "getExistingDirectory",
        "getExistingDirectoryUrl",
        "getOpenFileName",
        "getOpenFileNames",
        "getOpenFileUrl",
        "getOpenFileUrls",
        "getSaveFileName",
        "getSaveFileUrl",
    ),
}


@pytest.fixture(scope="session")
def qapp() -> QApplication:
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance()
    if app is None:
        app = QApplication([])
    assert isinstance(app, QApplication)
    return app


@pytest.fixture(autouse=True)
def fail_on_modal_dialogs(monkeypatch: pytest.MonkeyPatch) -> Iterator[None]:
    """Fail a test that opens a modal dialog, which would block the test run.

    The calls are also checked after the test, because an error that is raised in a
    slot does not reach the test. A test can still replace the calls itself.
    """
    opened_dialogs: list[str] = []

    def create_guard(name: str):
        def guard(*args: object, **kwargs: object) -> None:
            opened_dialogs.append(name)
            raise AssertionError(f"The test opened a modal dialog with {name}()")

        return guard

    for dialog_class, method_names in _MODAL_CALLS.items():
        for method_name in method_names:
            guard = create_guard(f"{dialog_class.__name__}.{method_name}")
            monkeypatch.setattr(dialog_class, method_name, guard)
    yield
    assert opened_dialogs == [], (
        "The test opened modal dialogs. Replace them in the test."
    )
