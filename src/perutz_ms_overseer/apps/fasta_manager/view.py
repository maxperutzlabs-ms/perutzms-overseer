import pathlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutz_ms_overseer.widgets.path_selector import PathSelectionWidget


class CheckedListItem(QListWidgetItem):
    def __init__(self, filename: str):
        super().__init__()
        self.setText(filename)
        self.setCheckState(Qt.CheckState.Checked)


class FastaManagerView(QWidget):
    destination_selected = Signal(pathlib.Path)
    repository_files_selected = Signal(list)
    regex_changed = Signal(str)
    combine_fasta = Signal(str)
    combine_fasta_fragpipe = Signal(str)

    def __init__(self):
        super().__init__()
        self._setup_ui()
        self._setup_connections()
        self.repository_path: str = pathlib.Path().home().as_posix()

    def get_selected_files(self) -> list[str]:
        return [
            self.file_list.item(i).text()
            for i in range(self.file_list.count())
            if self.file_list.item(i).checkState() == Qt.CheckState.Checked
        ]

    def get_destination(self) -> str:
        destination = self.destination_select_widget.get_path()
        if destination is None:
            return ""
        return destination.as_posix()

    def set_destination(self, path: pathlib.Path):
        self.destination_select_widget.set_path(path)

    def set_regex(self, pattern: str):
        self.regex_edit.setText(pattern)

    def set_repository_path(self, path: pathlib.Path):
        self.repository_path = path.as_posix()

    def set_fasta_files(self, files: list[pathlib.Path]):
        self.file_list.clear()
        for file in files:
            self.file_list.addItem(CheckedListItem(file.name))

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
            placeholder_text="Select destination for copying FASTA files",
        )

        # Regex pattern
        self.regex_edit = QLineEdit("")
        self.regex_label = QLabel("Regex for FASTA selection:")

        # Fasta file list
        self.file_list = QListWidget()

        # Action buttons
        self.destination_scan_button = QPushButton("Scan destination")
        self.add_contaminants_button = QPushButton("Add contaminants from GitHub")
        self.add_from_repository_button = QPushButton("Add FASTA from repository")

        # Combine FASTA buttons
        self.combine_fasta_button = QPushButton("Create combined FASTA")
        self.combine_fragpipe_fasta_button = QPushButton(
            "Create combined FASTA for FragPipe"
        )

        # Window layout
        dest_layout = QHBoxLayout()
        dest_layout.addWidget(self.destination_select_widget)

        regex_layout = QHBoxLayout()
        regex_layout.addWidget(self.regex_label)
        regex_layout.addWidget(self.regex_edit)

        action_layout = QHBoxLayout()
        action_layout.addWidget(self.destination_scan_button)
        action_layout.addWidget(self.add_contaminants_button)
        action_layout.addWidget(self.add_from_repository_button)

        separator = QFrame()
        separator.setFrameShape(QFrame.Shape.HLine)
        separator.setFrameShadow(QFrame.Shadow.Sunken)

        bottom_layout = QHBoxLayout()
        bottom_layout.addWidget(self.combine_fragpipe_fasta_button)
        bottom_layout.addWidget(self.combine_fasta_button)

        main_layout = QVBoxLayout()
        main_layout.addLayout(dest_layout)
        main_layout.addLayout(regex_layout)
        main_layout.addWidget(self.file_list)
        main_layout.addLayout(action_layout)
        main_layout.addWidget(separator)
        main_layout.addLayout(bottom_layout)

        self.setLayout(main_layout)

    def _setup_connections(self):
        self.destination_select_widget.path_changed.connect(self.destination_selected)
        self.regex_edit.editingFinished.connect(self._on_regex_changed)
        self.add_from_repository_button.clicked.connect(self._select_repository_files)
        self.combine_fasta_button.clicked.connect(self._select_file_for_combining_fasta)
        self.combine_fragpipe_fasta_button.clicked.connect(
            self._select_file_for_combining_fragpipe_fasta
        )

    def _select_repository_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Repository File", self.repository_path
        )
        self.repository_files_selected.emit(
            [pathlib.Path(file_path) for file_path in file_paths]
        )

    def _select_file_for_combining_fasta(self):
        filenames = self.get_selected_files()
        if not filenames:
            suggested_name = pathlib.Path(self.get_destination())
        else:
            directory = pathlib.Path(self.get_destination())
            file_basenames = [pathlib.Path(name).stem for name in filenames]
            suggested_name = directory / ("_".join(file_basenames) + ".fasta")

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save combined FASTA file",
            str(suggested_name),
            "FASTA files (*.fasta)",
        )
        if file_path:
            self.combine_fasta.emit(file_path)

    def _select_file_for_combining_fragpipe_fasta(self):
        filenames = self.get_selected_files()
        if not filenames:
            suggested_name = pathlib.Path(self.get_destination())
        else:
            directory = pathlib.Path(self.get_destination())
            file_basenames = [pathlib.Path(name).stem for name in filenames]
            suggested_name = directory / ("REV_" + "_".join(file_basenames) + ".fasta")

        file_path, _ = QFileDialog.getSaveFileName(
            self,
            "Save combined FragPipe FASTA file with decoys",
            str(suggested_name),
            "FASTA files (*.fasta)",
        )
        if file_path:
            self.combine_fasta_fragpipe.emit(file_path)

    def _on_regex_changed(self):
        self.regex_changed.emit(self.regex_edit.text())


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = FastaManagerView()
    main_window.show()

    main_app.exec()
