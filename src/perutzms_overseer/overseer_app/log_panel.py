import html as _html
import logging
import time

from PySide6.QtCore import Signal
from PySide6.QtGui import QFontDatabase
from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QPushButton,
    QTextEdit,
    QVBoxLayout,
    QWidget,
)

_LOG_LEVEL_COLORS: dict[int, str] = {
    logging.DEBUG: "#888888",
    logging.INFO: "#222222",
    logging.WARNING: "#B05A00",
    logging.ERROR: "#CC0000",
    logging.CRITICAL: "#880000",
}
_APP_LOG_PREFIX = "perutzms_overseer.apps."
_PKG_LOG_PREFIX = "perutzms_overseer."
_BUTTON_STYLE = "height: 20px; min-width: 56px; padding: 0 8px; font-size: 8pt;"


def _level_color(levelno: int) -> str:
    for threshold in (logging.CRITICAL, logging.ERROR, logging.WARNING, logging.INFO):
        if levelno >= threshold:
            return _LOG_LEVEL_COLORS[threshold]
    return _LOG_LEVEL_COLORS[logging.DEBUG]


class LogPanel(QWidget):
    """Scrollable, syntax-colored log display with a count status bar.

    The status bar also has buttons to open the settings file and the log folder.
    """

    open_settings_requested = Signal()
    open_log_folder_requested = Signal()

    _info_count: int
    _warning_count: int
    _error_count: int

    def __init__(self):
        super().__init__()
        self._info_count = 0
        self._warning_count = 0
        self._error_count = 0
        self._setup_ui()

    def _setup_ui(self) -> None:
        layout = QVBoxLayout()
        layout.setContentsMargins(0, 2, 0, 2)
        layout.setSpacing(2)

        # --- Log text area ---
        self.text_edit = QTextEdit()
        self.text_edit.setReadOnly(True)
        self.text_edit.setLineWrapMode(QTextEdit.LineWrapMode.NoWrap)

        mono_family = QFontDatabase.systemFont(
            QFontDatabase.SystemFont.FixedFont
        ).family()
        self.text_edit.setStyleSheet(f"font-family: '{mono_family}'; font-size: 8pt;")

        # Eliminate the default paragraph spacing between appended lines
        self.text_edit.document().setDefaultStyleSheet(
            "p, li { margin: 0; padding: 0; }"
        )

        # --- Status bar ---
        status_layout = QHBoxLayout()
        status_layout.setContentsMargins(4, 0, 4, 0)
        status_layout.setSpacing(0)

        self._info_label = QLabel()
        self._warning_label = QLabel()
        self._error_label = QLabel()

        self._clear_button = QPushButton("Clear log")
        self._clear_button.setStyleSheet(_BUTTON_STYLE)
        self._settings_button = QPushButton("Open settings")
        self._settings_button.setStyleSheet(_BUTTON_STYLE)
        self._settings_button.setToolTip(
            "Open the settings file in a text editor.\n"
            "Restart the app to apply your changes."
        )
        self._log_folder_button = QPushButton("Open log folder")
        self._log_folder_button.setStyleSheet(_BUTTON_STYLE)
        self._log_folder_button.setToolTip(
            "Open the folder that contains the log file."
        )

        status_layout.addWidget(self._info_label)
        status_layout.addSpacing(16)
        status_layout.addWidget(self._warning_label)
        status_layout.addSpacing(16)
        status_layout.addWidget(self._error_label)
        status_layout.addStretch()
        status_layout.addWidget(self._settings_button)
        status_layout.addSpacing(4)
        status_layout.addWidget(self._log_folder_button)
        status_layout.addSpacing(4)
        status_layout.addWidget(self._clear_button)

        layout.addWidget(self.text_edit)
        layout.addLayout(status_layout)
        self.setLayout(layout)

        self._update_status_labels()
        self._clear_button.clicked.connect(self._clear)
        self._settings_button.clicked.connect(self.open_settings_requested.emit)
        self._log_folder_button.clicked.connect(self.open_log_folder_requested.emit)

    def append_record(self, record: logging.LogRecord) -> None:
        """Append a formatted, colored log record.

        Safe to call via a Qt signal from any thread.
        """
        time_str = time.strftime("%H:%M:%S", time.localtime(record.created))
        level_str = record.levelname.ljust(8)
        module_name = _shorten_logger_name(record.name)
        message = _html.escape(record.getMessage())
        color = _level_color(record.levelno)
        weight = "bold" if record.levelno >= logging.CRITICAL else "normal"

        line = (
            f'<span style="color:#888888;">{time_str}</span>'
            f"&nbsp;&nbsp;"
            f'<span style="white-space:pre; color:{color}; font-weight:{weight};">'
            f"{level_str}</span>"
            f"&nbsp;&nbsp;"
            f'<span style="color:#6a6a6a;">{module_name}</span>'
            f"&nbsp;&mdash;&nbsp;"
            f'<span style="color:{color}; font-weight:{weight};">{message}</span>'
        )

        scrollbar = self.text_edit.verticalScrollBar()
        at_bottom = scrollbar.value() >= scrollbar.maximum() - 4

        self.text_edit.append(line)

        if at_bottom:
            scrollbar.setValue(scrollbar.maximum())

        if record.levelno >= logging.ERROR:
            self._error_count += 1
        elif record.levelno >= logging.WARNING:
            self._warning_count += 1
        elif record.levelno >= logging.INFO:
            self._info_count += 1

        self._update_status_labels()

    def _clear(self) -> None:
        self.text_edit.clear()
        self._info_count = 0
        self._warning_count = 0
        self._error_count = 0
        self._update_status_labels()

    def _update_status_labels(self) -> None:
        font_size = "8pt"
        self._info_label.setText(f"Info: {self._info_count}")
        self._info_label.setStyleSheet(f"color: #777777; font-size: {font_size};")

        self._warning_label.setText(f"Warn: {self._warning_count}")
        if self._warning_count > 0:
            self._warning_label.setStyleSheet(
                f"color: #E07B00; font-weight: bold; font-size: {font_size};"
            )
        else:
            self._warning_label.setStyleSheet(
                f"color: #777777; font-size: {font_size};"
            )

        self._error_label.setText(f"Errors: {self._error_count}")
        if self._error_count > 0:
            self._error_label.setStyleSheet(
                f"color: #CC2200; font-weight: bold; font-size: {font_size};"
            )
        else:
            self._error_label.setStyleSheet(f"color: #777777; font-size: {font_size};")


def _shorten_logger_name(name: str) -> str:
    if name.startswith(_APP_LOG_PREFIX):
        return name[len(_APP_LOG_PREFIX) :]
    elif name.startswith(_PKG_LOG_PREFIX):
        return name[len(_PKG_LOG_PREFIX) :]
    elif name.count(".") >= 2:
        return ".".join(name.split(".")[-2:])
    return name
