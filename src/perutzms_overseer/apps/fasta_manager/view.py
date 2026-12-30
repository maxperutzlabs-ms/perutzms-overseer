import pathlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFileDialog,
    QFrame,
    QHBoxLayout,
    QListWidget,
    QListWidgetItem,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.widgets.path_selector import PathSelectionWidget


class CheckedListItem(QListWidgetItem):
    def __init__(self, filename: str, checked: bool):
        super().__init__()
        self.setText(filename)
        self.setCheckState(
            Qt.CheckState.Checked if checked else Qt.CheckState.Unchecked
        )


class FastaManagerView(QWidget):
    destination_selected = Signal(pathlib.Path)
    repository_files_selected = Signal(list)
    combine_fasta = Signal(str)
    combine_fasta_fragpipe = Signal(str)

    def __init__(self):
        super().__init__()
        self._setup_ui()
        self._setup_connections()
        self.repository_path: str = pathlib.Path().home().as_posix()

    def get_selected_files(self) -> list[str]:
        return [name for name, ticked in self.get_tick_marks().items() if ticked]

    def get_tick_marks(self) -> dict[str, bool]:
        """Return for each listed file name whether the file is ticked."""
        items = [self.file_list.item(i) for i in range(self.file_list.count())]
        return {
            item.text(): item.checkState() == Qt.CheckState.Checked for item in items
        }

    def get_destination(self) -> str:
        destination = self.destination_select_widget.get_path()
        if destination is None:
            return ""
        return destination.as_posix()

    def set_destination(self, path: pathlib.Path):
        self.destination_select_widget.set_path(path)

    def set_repository_path(self, path: pathlib.Path):
        self.repository_path = path.as_posix()

    def set_fasta_files(self, tick_marks: dict[str, bool]):
        """List the files, given as file names and whether each one is ticked."""
        self.file_list.clear()
        for filename, ticked in tick_marks.items():
            self.file_list.addItem(CheckedListItem(filename, ticked))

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
            button_tooltip=(
                "Select the folder whose FASTA files are listed.\n"
                "Copied and downloaded FASTA files are saved there."
            ),
            placeholder_text="Select destination for copying FASTA files",
        )

        # Fasta file list
        self.file_list = QListWidget()

        # Action buttons
        self.destination_scan_button = QPushButton("Scan destination")
        self.destination_scan_button.setToolTip(
            "Update the list after files were changed outside the app.\n"
            "Problems in the FASTA files are shown in the log."
        )
        self.add_contaminants_button = QPushButton("Add contaminants from GitHub")
        self.add_contaminants_button.setToolTip(
            "Download the contaminants FASTA of the facility to the destination.\n"
            "An existing file is not replaced."
        )
        self.add_from_repository_button = QPushButton("Add FASTA from repository")
        self.add_from_repository_button.setToolTip(
            "Select FASTA files and copy them to the destination.\n"
            "Existing files are not replaced."
        )

        # Combine FASTA buttons
        self.combine_fasta_button = QPushButton("Create combined FASTA")
        self.combine_fasta_button.setToolTip(
            "Combine the ticked files into one FASTA file without adding decoys.\n"
            "Identical entries are written only once."
        )
        self.combine_fragpipe_fasta_button = QPushButton(
            "Create combined FASTA for FragPipe"
        )
        self.combine_fragpipe_fasta_button.setToolTip(
            "Combine the ticked files into one FASTA file and add a decoy with\n"
            "the reversed sequence and the prefix 'rev_' for each protein.\n"
            "Identical entries are written only once."
        )

        # Window layout
        dest_layout = QHBoxLayout()
        dest_layout.addWidget(self.destination_select_widget)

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
        main_layout.addWidget(self.file_list)
        main_layout.addLayout(action_layout)
        main_layout.addWidget(separator)
        main_layout.addLayout(bottom_layout)

        self.setLayout(main_layout)

    def _setup_connections(self):
        self.destination_select_widget.path_changed.connect(self.destination_selected)
        self.add_from_repository_button.clicked.connect(self._select_repository_files)
        self.combine_fasta_button.clicked.connect(self._select_file_for_combining_fasta)
        self.combine_fragpipe_fasta_button.clicked.connect(
            self._select_file_for_combining_fragpipe_fasta
        )

    def _select_repository_files(self):
        file_paths, _ = QFileDialog.getOpenFileNames(
            self, "Select Repository File", self.repository_path
        )
        if file_paths:
            self.repository_files_selected.emit(
                [pathlib.Path(file_path) for file_path in file_paths]
            )

    def _select_file_for_combining_fasta(self):
        filenames = self.get_selected_files()
        if not filenames:
            self.show_info("Tick at least one FASTA file to combine.")
            return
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
            self.show_info("Tick at least one FASTA file to combine.")
            return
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


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = FastaManagerView()
    main_window.show()

    main_app.exec()
