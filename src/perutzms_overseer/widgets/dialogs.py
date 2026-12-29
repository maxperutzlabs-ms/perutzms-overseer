from __future__ import annotations

from PySide6.QtCore import Qt
from PySide6.QtWidgets import QMessageBox, QWidget


def confirm(
    parent: QWidget,
    title: str,
    text: str,
    confirm_text: str,
    details: str = "",
    cancel_text: str = "Cancel",
) -> bool:
    """Ask the user to confirm an action, with declining as the default answer.

    Args:
        parent: The widget that the dialog belongs to.
        title: The window title.
        text: The question, shown as plain text.
        confirm_text: The text of the button that confirms the action.
        details: Text that is shown only after a click on "Show Details". If empty
            (default), the dialog does not have this button.
        cancel_text: The text of the button that declines the action.

    Returns:
        True only if the user clicks the button with `confirm_text`.
    """
    box = QMessageBox(parent)
    box.setIcon(QMessageBox.Icon.Question)
    box.setWindowTitle(title)
    box.setTextFormat(Qt.TextFormat.PlainText)
    box.setText(text)
    box.setDetailedText(details)
    confirm_button = box.addButton(confirm_text, QMessageBox.ButtonRole.AcceptRole)
    cancel_button = box.addButton(QMessageBox.StandardButton.Cancel)
    cancel_button.setText(cancel_text)
    box.setDefaultButton(cancel_button)
    box.setEscapeButton(cancel_button)
    box.exec()
    is_confirmed = box.clickedButton() is confirm_button
    # The parent would keep the dialog otherwise
    box.deleteLater()
    return is_confirmed
