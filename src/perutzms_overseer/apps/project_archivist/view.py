import pathlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QGridLayout,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QProgressBar,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.widgets.dialogs import confirm
from perutzms_overseer.widgets.path_selector import PathSelectionWidget


class ProjectArchivistView(QWidget):
    """View for the Project Archivist app."""

    create_archive_requested = Signal()
    cancel_requested = Signal()
    project_selected = Signal(pathlib.Path)
    destination_selected = Signal(pathlib.Path)

    def __init__(self):
        super().__init__()
        self.destination_path = ""
        self._setup_ui()
        self._setup_connections()

    def set_default_destination(self, path: pathlib.Path):
        self.destination_select_widget.set_browser_default_path(path)

    def set_destination(self, path: pathlib.Path | None):
        self.destination_select_widget.set_path(path)

    def set_project(self, path: pathlib.Path | None):
        self.project_select_widget.set_path(path)

    def set_archive_enabled(self, enabled: bool):
        self.create_archive_button.setEnabled(enabled)

    def show_progress(self, text: str, done: int, total: int):
        """Show the progress of a running task.

        If the total is 0, the bar only shows that something is running.
        """
        self.status_label.setText(text)
        # Percent, because the bar cannot show file sizes over 2 GB
        self.progress_bar.setRange(0, 100 if total else 0)
        self.progress_bar.setValue(100 * done // total if total else 0)
        self.progress_bar.show()
        self.cancel_button.setEnabled(True)

    def show_cancelling(self):
        """Show that the running task will stop soon."""
        self.status_label.setText("Cancelling ...")
        self.cancel_button.setEnabled(False)

    def end_progress(self, text: str):
        """Hide the progress when no task is running, and show a final status."""
        self.status_label.setText(text)
        self.progress_bar.hide()
        self.cancel_button.setEnabled(False)

    def show_error(self, message):
        """Show an error message dialog."""
        QMessageBox.critical(self, "Error", message)

    def show_info(self, message: str):
        """Show an information message dialog."""
        QMessageBox.information(self, "Info", message, QMessageBox.StandardButton.Ok)

    def confirm_archiving(self, text: str, details: str) -> bool:
        """Ask whether to start archiving, and return True if the user confirms it."""
        return confirm(self, "Archive project", text, "Start archiving", details)

    def confirm_close(self, text: str) -> bool:
        """Ask whether to cancel archiving and close the app."""
        return confirm(self, "Close the app", text, "Cancel archiving and close")

    def _setup_ui(self):
        # Destination directory
        self.destination_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=True,
            button_text="Select destination",
            button_tooltip=(
                "Select the folder in which the archive is created,\n"
                "as a new folder with the name of the project."
            ),
            placeholder_text="Select destination directory for archiving",
            use_default_layout=False,
        )
        destination_select_button, destination_path_edit, destination_reveal_button = (
            self.destination_select_widget.get_widgets()
        )

        self.project_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=True,
            button_text="Select project",
            button_tooltip=(
                "Select the project to archive.\n"
                "This does not change the folders of the other tools."
            ),
            placeholder_text="Select project directory that should be archived",
            use_default_layout=False,
        )
        project_select_button, project_path_edit, project_reveal_button = (
            self.project_select_widget.get_widgets()
        )

        # Action buttons
        self.create_archive_button = QPushButton("Archive Project")
        self.create_archive_button.setToolTip(
            "Copy the project to the destination, without raw data and temporary\n"
            "files. The project itself is not changed. Before archiving starts, you\n"
            "see what will be skipped and can still cancel."
        )
        self.create_archive_button.setEnabled(False)
        self.cancel_button = QPushButton("Cancel")
        self.cancel_button.setToolTip(
            "Stop archiving. An unfinished archive stays in the destination,\n"
            "in a folder ending in '.incomplete'."
        )
        self.cancel_button.setEnabled(False)

        # Progress
        self.progress_bar = QProgressBar()
        self.progress_bar.hide()
        self.status_label = QLabel()
        self.status_label.setTextFormat(Qt.TextFormat.PlainText)
        self.status_label.setWordWrap(True)

        # Window layout
        folder_layout = QGridLayout()
        folder_layout.addWidget(destination_select_button, 0, 0)
        folder_layout.addWidget(destination_path_edit, 0, 1)
        folder_layout.addWidget(destination_reveal_button, 0, 2)
        folder_layout.addWidget(project_select_button, 1, 0)
        folder_layout.addWidget(project_path_edit, 1, 1)
        folder_layout.addWidget(project_reveal_button, 1, 2)

        action_layout = QHBoxLayout()
        action_layout.addWidget(self.create_archive_button, 1)
        action_layout.addWidget(self.cancel_button)

        main_layout = QVBoxLayout()
        main_layout.addLayout(folder_layout)
        main_layout.addSpacing(10)
        main_layout.addLayout(action_layout)
        main_layout.addWidget(self.progress_bar)
        main_layout.addWidget(self.status_label)
        main_layout.addStretch(1)

        self.setLayout(main_layout)

    def _setup_connections(self):
        """Set up signal connections."""
        self.destination_select_widget.path_changed.connect(self.destination_selected)
        self.project_select_widget.path_changed.connect(self.project_selected)
        self.create_archive_button.clicked.connect(self.create_archive_requested.emit)
        self.cancel_button.clicked.connect(self.cancel_requested.emit)


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = ProjectArchivistView()
    main_window.show()

    main_app.exec()
