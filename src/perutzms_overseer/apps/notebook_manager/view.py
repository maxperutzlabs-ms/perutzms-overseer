import pathlib

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.widgets.path_selector import PathSelectionWidget


class NotebookManagerView(QWidget):
    destination_selected = Signal(pathlib.Path)
    repository_files_selected = Signal(list)

    repository_path: str

    def __init__(self):
        super().__init__()
        self._setup_ui()
        self._setup_connections()
        self.repository_path = pathlib.Path().home().as_posix()

    def get_destination(self) -> pathlib.Path | None:
        return self.destination_select_widget.get_path()

    def set_destination(self, path: pathlib.Path | None):
        self.destination_select_widget.set_path(path)

    def set_repository_path(self, path: pathlib.Path):
        self.repository_path = path.as_posix()

    def show_error(self, message: str):
        QMessageBox.critical(self, "Error", message)

    def show_info(self, message: str):
        QMessageBox.information(self, "Info", message, QMessageBox.StandardButton.Ok)

    def _setup_ui(self):
        # Destination selection widgets
        self.destination_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=True,
            button_text="Select destination",
            button_tooltip="Select the folder that notebooks are copied to.",
            placeholder_text="Select destination for copying notebook files",
        )

        # Action buttons
        self.add_from_repository_button = QPushButton("Copy notebook from repository")
        self.add_from_repository_button.setToolTip(
            "Select one or more notebooks and copy them to the destination.\n"
            "Existing files are not replaced."
        )

        # Window layout
        action_layout = QHBoxLayout()
        action_layout.addWidget(self.add_from_repository_button)

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.destination_select_widget)
        main_layout.addSpacing(10)
        main_layout.addLayout(action_layout)
        main_layout.addStretch(1)

        self.setLayout(main_layout)

    def _setup_connections(self):
        self.destination_select_widget.path_changed.connect(self.destination_selected)
        self.add_from_repository_button.clicked.connect(self._select_repository_files)

    def _select_repository_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self,
            "Select notebook",
            self.repository_path,
            "Jupyter notebooks (*.ipynb)",
        )
        if file_paths:
            self.repository_files_selected.emit(
                [pathlib.Path(file_path) for file_path in file_paths]
            )


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = NotebookManagerView()
    main_window.show()

    main_app.exec()
