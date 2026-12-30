import pathlib

from PySide6.QtCore import Signal
from PySide6.QtWidgets import (
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.widgets.dialogs import confirm
from perutzms_overseer.widgets.path_selector import PathSelectionWidget


class RawfileAnalyzerView(QWidget):
    rawfile_dir_selected = Signal(pathlib.Path)
    create_metadata_table_requested = Signal()

    def __init__(self):
        super().__init__()
        self._setup_ui()
        self._setup_connections()

    def get_rawfile_dir(self) -> str:
        return str(self.rawfile_dir_select_widget.get_path())

    def set_rawfile_dir(self, path: pathlib.Path):
        self.rawfile_dir_select_widget.set_path(path)

    def show_error(self, message: str):
        QMessageBox.critical(self, "Error", message)

    def show_info(self, message: str):
        QMessageBox.information(self, "Info", message, QMessageBox.StandardButton.Ok)

    def confirm_overwrite(self, text: str) -> bool:
        """Ask whether to overwrite an existing metadata table."""
        return confirm(self, "Overwrite metadata table", text, "Overwrite")

    def _setup_ui(self):
        # Rawfile directory
        self.rawfile_dir_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=True,
            button_text="Select directory",
            button_tooltip=(
                "Select the folder that contains the raw files.\n"
                "The metadata table is also saved there."
            ),
            placeholder_text="Select directory for analyzing rawfiles",
        )
        self.create_metadata_table_button = QPushButton("Create rawfile metadata table")
        self.create_metadata_table_button.setToolTip(
            "Save a table with the injected amount, acquisition time, file size\n"
            "and run number of each raw file in the selected directory.\n"
            "Run numbers are taken from the file names if every file is a timsHT file\n"
            "with a number after the last '_' in its name. Otherwise, the files are\n"
            "numbered by acquisition time."
        )

        # Window layout
        action_button_layout = QHBoxLayout()
        action_button_layout.addWidget(self.create_metadata_table_button)

        main_layout = QVBoxLayout()
        main_layout.addWidget(self.rawfile_dir_select_widget)
        main_layout.addSpacing(10)
        main_layout.addLayout(action_button_layout)
        main_layout.addStretch(1)  # Add stretch to push the layout to the top

        self.setLayout(main_layout)

    def _setup_connections(self):
        self.rawfile_dir_select_widget.path_changed.connect(self.rawfile_dir_selected)
        self.create_metadata_table_button.clicked.connect(
            self.create_metadata_table_requested.emit
        )


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = RawfileAnalyzerView()
    main_window.show()

    main_app.exec()
