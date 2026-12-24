"""Reporting of unexpected errors in the log and in a dialog."""

from __future__ import annotations

import logging
import sys
from types import TracebackType

import shiboken6
from PySide6.QtCore import Qt, QThread
from PySide6.QtWidgets import QMessageBox, QWidget

from perutzms_overseer import config

logger = logging.getLogger(__name__)

_UNEXPECTED_ERROR_BOX = "unexpected-error"


def install_excepthook(parent: QWidget) -> None:
    """Log uncaught errors with their traceback and show them in a dialog.

    Qt passes errors raised in event handlers and slots to `sys.excepthook`, and
    the app keeps running. Errors in other threads, or after `parent` is deleted,
    are only logged, because only the GUI thread may show dialogs. Errors that are
    not an `Exception`, such as `KeyboardInterrupt`, go to Python's default hook.

    Args:
        parent: The widget that the dialogs belong to.
    """

    def excepthook(
        kind: type[BaseException],
        error: BaseException,
        traceback: TracebackType | None,
    ) -> None:
        if not isinstance(error, Exception):
            sys.__excepthook__(kind, error, traceback)
            return
        logger.error(
            "Unexpected error: %s", _describe(error), exc_info=(kind, error, traceback)
        )
        if shiboken6.isValid(parent) and QThread.currentThread() is parent.thread():
            _show_unexpected_error(parent, error)

    sys.excepthook = excepthook


def show_startup_warning(parent: QWidget, title: str, text: str) -> None:
    """Show a warning before the event loop runs, and wait until the user closes it."""
    _create_message_box(parent, QMessageBox.Icon.Warning, title, text).exec()


def _show_unexpected_error(parent: QWidget, error: Exception) -> None:
    """Show the error, unless the dialog of an earlier unexpected error is open."""
    if parent.findChild(QMessageBox, _UNEXPECTED_ERROR_BOX) is not None:
        return
    box = _create_message_box(
        parent,
        QMessageBox.Icon.Critical,
        "Unexpected error",
        "Something went wrong, and the last action may be incomplete.\n\n"
        f"{_describe(error)}\n\n"
        f"Details are in the log file:\n{config.get_log_path()}",
    )
    box.setObjectName(_UNEXPECTED_ERROR_BOX)
    if QThread.currentThread().loopLevel() > 0:
        box.open()
    else:
        # The app failed during its start and is about to exit, so wait for the user.
        box.exec()


def _create_message_box(
    parent: QWidget, icon: QMessageBox.Icon, title: str, text: str
) -> QMessageBox:
    """Create a dialog with plain text that the user can select and copy."""
    box = QMessageBox(icon, title, text, QMessageBox.StandardButton.Ok, parent)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setTextInteractionFlags(Qt.TextInteractionFlag.TextSelectableByMouse)
    box.setAttribute(Qt.WidgetAttribute.WA_DeleteOnClose)
    return box


def _describe(error: Exception) -> str:
    name = type(error).__name__
    return f"{name}: {error}" if str(error) else name
