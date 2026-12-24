from collections.abc import Callable

from PySide6.QtCore import Qt
from PySide6.QtGui import QCloseEvent
from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QMessageBox,
    QSplitter,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.overseer_app.log_panel import LogPanel


class AppContainerWidget(QStackedWidget):
    def __init__(self):
        super().__init__()


class OverseerView(QWidget):
    """Main window.

    Attributes:
        confirm_close: Function that returns False if the window must stay open. It is
            called when the user closes the window.
    """

    confirm_close: Callable[[], bool]

    def __init__(self):
        super().__init__()
        self.confirm_close = lambda: True
        self._setup_ui()

    def show_error(self, message: str):
        """Show an error message dialog."""
        QMessageBox.critical(self, "Error", message)

    def closeEvent(self, event: QCloseEvent) -> None:  # noqa: N802
        if self.confirm_close():
            super().closeEvent(event)
        else:
            event.ignore()

    def _setup_ui(self):
        # Set the size of the main window
        self.Width = 1000
        self.Height = int(0.618 * self.Width)
        self.resize(self.Width, self.Height)

        # Create the main layout
        main_layout = QHBoxLayout()
        self.left_layout = QVBoxLayout()
        self.right_layout_splitter = QSplitter(Qt.Orientation.Vertical)
        self.right_layout_splitter.setChildrenCollapsible(False)
        self.right_layout_splitter.setHandleWidth(8)

        # Create right top area: project manager + app container in a plain widget
        right_top_container = QWidget()
        right_top_container.setAttribute(Qt.WidgetAttribute.WA_StyledBackground, True)
        right_top_container.setObjectName("AppTopArea")
        right_top_container.setStyleSheet("#AppTopArea { background: transparent; }")

        right_top_layout = QVBoxLayout(right_top_container)
        right_top_layout.setContentsMargins(0, 0, 0, 0)

        # Create the four widgets
        self.app_toolbar = QListWidget()
        self.app_toolbar.setFixedWidth(160)

        self.project_manager_container = AppContainerWidget()
        self.project_manager_container.setMinimumHeight(125)

        self.app_container = AppContainerWidget()
        self.app_container.setMinimumHeight(250)

        self.log_panel = LogPanel()
        self.log_panel.setMinimumHeight(65)

        # Assemble layouts
        main_layout.addLayout(self.left_layout, stretch=1)
        main_layout.addWidget(self.right_layout_splitter, stretch=4)

        self.left_layout.addWidget(self.app_toolbar)
        self.right_layout_splitter.addWidget(right_top_container)
        self.right_layout_splitter.addWidget(self.log_panel)
        self.right_layout_splitter.setSizes([self.Height - 95, 95])

        right_top_layout.addWidget(self.project_manager_container, stretch=1)
        right_top_layout.addWidget(self.app_container, stretch=9)

        self.setLayout(main_layout)


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = OverseerView()
    main_window.show()

    main_app.exec()
