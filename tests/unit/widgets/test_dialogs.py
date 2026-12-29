from __future__ import annotations

from collections.abc import Callable

import pytest
from PySide6.QtWidgets import QAbstractButton, QApplication, QMessageBox, QWidget

from perutzms_overseer.widgets.dialogs import confirm


def _find_button(box: QMessageBox, text: str) -> QAbstractButton:
    return next(button for button in box.buttons() if button.text() == text)


@pytest.mark.unit
class TestConfirm:
    @pytest.mark.parametrize(
        ("action", "expected"),
        [
            (lambda box: box.close(), False),
            (lambda box: _find_button(box, "Skip").click(), False),
            (lambda box: _find_button(box, "Start").click(), True),
        ],
        ids=["close", "decline", "confirm"],
    )
    def test_only_the_named_button_confirms(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        action: Callable[[QMessageBox], object],
        expected: bool,
    ):
        def show_and_act(box: QMessageBox) -> None:
            box.show()
            assert box.defaultButton().text() == "Skip"
            action(box)

        monkeypatch.setattr(QMessageBox, "exec", show_and_act)
        is_confirmed = confirm(QWidget(), "title", "text", "Start", "details", "Skip")
        assert is_confirmed is expected
