import pathlib

from PySide6.QtCore import Qt, Signal
from PySide6.QtWidgets import (
    QFrame,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from perutzms_overseer.widgets.dialogs import confirm
from perutzms_overseer.widgets.path_selector import PathSelectionWidget


class ProjectManagerView(QWidget):
    project_path_selected = Signal(pathlib.Path)
    create_project_requested = Signal()
    load_project_requested = Signal()

    def __init__(self):
        super().__init__()

        self._default_folder_selection_path = pathlib.Path().home().as_posix()

        self._setup_ui()
        self._setup_connections()

    def set_project_path(self, path: pathlib.Path):
        self.project_select_widget.set_path(path)

    def set_active_project_label_text(self, text: str):
        self.active_project_label.setText(text)

    def show_error(self, message: str):
        QMessageBox.critical(self, "Error", message)

    def show_info(self, message: str):
        QMessageBox.information(self, "Info", message, QMessageBox.StandardButton.Ok)

    def confirm_add_folders(self, text: str) -> bool:
        """Ask whether to add the project folders to a non-empty folder."""
        return confirm(self, "Folder is not empty", text, "Add folders")

    def _setup_ui(self):
        """Initialize the UI components."""
        self.project_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=False,
            button_text="Select Project",
            placeholder_text="Select project folder ...",
            use_default_layout=False,
        )
        project_select_button, project_path_edit, project_reveal_button = (
            self.project_select_widget.get_widgets()
        )

        self.project_status_label = QLabel()
        self.project_status_label.setText("Active project:")
        self.project_status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.active_project_label = QLabel()
        self.active_project_label.setText("no project loaded ...")
        self.active_project_label.setMinimumWidth(150)
        self.active_project_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.create_button = QPushButton("Create Project Directory")
        self.load_button = QPushButton("Load Project")

        # Action buttons layout
        button_layout = QHBoxLayout()
        button_layout.addWidget(project_select_button)
        button_layout.addWidget(self.create_button)
        button_layout.addWidget(self.load_button)

        # Project selection layout
        project_path_layout = QHBoxLayout()
        project_path_layout.addWidget(project_path_edit)
        project_path_layout.addWidget(project_reveal_button)

        project_status_frame = QFrame()
        project_status_frame.setFrameShape(QFrame.Shape.StyledPanel)
        project_status_layout = QVBoxLayout(project_status_frame)
        project_status_layout.addWidget(self.project_status_label)
        project_status_layout.addWidget(self.active_project_label)

        project_selection_layout = QHBoxLayout()
        project_selection_layout.addLayout(project_path_layout)
        project_selection_layout.addWidget(project_status_frame)

        # Add widgets to main layout
        main_layout = QVBoxLayout()
        main_layout.addLayout(button_layout)
        main_layout.addLayout(project_selection_layout)
        main_layout.addStretch(1)

        self.setLayout(main_layout)

    def _setup_connections(self):
        self.create_button.clicked.connect(self._on_create_project)
        self.load_button.clicked.connect(self._on_load_project)
        self.project_select_widget.path_changed.connect(self.project_path_selected)

    def _on_create_project(self):
        self.create_project_requested.emit()

    def _on_load_project(self):
        self.load_project_requested.emit()


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    main_app = QApplication(sys.argv)

    main_window = ProjectManagerView()
    main_window.show()

    main_app.exec()
