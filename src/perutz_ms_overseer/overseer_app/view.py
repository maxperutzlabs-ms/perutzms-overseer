from PySide6.QtWidgets import (
    QHBoxLayout,
    QListWidget,
    QStackedWidget,
    QVBoxLayout,
    QWidget,
)


class AppContainerWidget(QStackedWidget):
    def __init__(self):
        super().__init__()
        # self.setContentsMargins(5, 5, 5, 5)


class OverseerView(QWidget):
    def __init__(self):
        super().__init__()
        self._setup_ui()

    def _setup_ui(self):
        # Set the size of the main window
        self.Width = 1000
        self.Height = int(0.618 * self.Width)
        self.resize(self.Width, self.Height)

        # Create the three main windows
        self.app_toolbar = QListWidget()
        self.app_toolbar.setFixedWidth(160)

        self.project_manager_container = AppContainerWidget()
        self.project_manager_container.setMinimumHeight(125)

        self.app_container = AppContainerWidget()
        self.app_container.setMinimumHeight(125)

        # Define the layout
        main_layout = QHBoxLayout()
        left_layout = QVBoxLayout()
        right_layout = QVBoxLayout()

        main_layout.addLayout(left_layout, stretch=1)
        main_layout.addLayout(right_layout, stretch=4)

        left_layout.addWidget(self.app_toolbar)

        right_layout.addWidget(self.project_manager_container, stretch=1)
        right_layout.addWidget(self.app_container, stretch=9)

        self.setLayout(main_layout)


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = OverseerView()
    main_window.show()

    main_app.exec()
