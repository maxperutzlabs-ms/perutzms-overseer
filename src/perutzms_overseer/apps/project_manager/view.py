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
    project_path_cleared = Signal()
    create_project_requested = Signal()
    load_project_requested = Signal()

    def __init__(self):
        super().__init__()

        self._default_folder_selection_path = pathlib.Path().home().as_posix()

        self._setup_ui()
        self._setup_connections()

    def set_project_path(self, path: pathlib.Path):
        self.project_select_widget.set_path(path)

    def set_active_project(self, path: pathlib.Path | None, selection_differs: bool):
        """Show the loaded project and whether the selected folder differs."""
        if selection_differs:
            self.project_status_label.setText(
                "Selected folder not loaded.\nActive project:"
            )
            self.project_status_label.setStyleSheet("color: #b45309;")
        else:
            self.project_status_label.setText("Active project:")
            self.project_status_label.setStyleSheet("")

        if path is None:
            self.active_project_label.setText("no project loaded ...")
            self.project_status_frame.setToolTip("")
        else:
            self.active_project_label.setText(f"<b>{path.name}</b>")
            self.project_status_frame.setToolTip(path.as_posix())

    def show_error(self, message: str):
        QMessageBox.critical(self, "Error", message)

    def show_info(self, message: str):
        QMessageBox.information(self, "Info", message, QMessageBox.StandardButton.Ok)

    def confirm_add_folders(self, text: str) -> bool:
        """Ask whether to add the project folders to a non-empty folder."""
        return confirm(self, "Folder is not empty", text, "Add folders")

    def confirm_create_subfolders(self, text: str) -> bool:
        """Ask whether to create the missing subfolders of a project."""
        return confirm(
            self,
            "Project folders are missing",
            text,
            "Create folders",
            cancel_text="Load without them",
        )

    def _setup_ui(self):
        """Initialize the UI components."""
        self.project_select_widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=False,
            button_text="Select Project",
            button_tooltip=(
                "Select a project folder. The tools use it only after\n"
                "you load the project."
            ),
            placeholder_text="Select project folder ...",
            use_default_layout=False,
        )
        project_select_button, project_path_edit, project_reveal_button = (
            self.project_select_widget.get_widgets()
        )

        self.project_status_label = QLabel()
        self.project_status_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.active_project_label = QLabel()
        self.active_project_label.setMinimumWidth(150)
        self.active_project_label.setAlignment(Qt.AlignmentFlag.AlignCenter)

        self.create_button = QPushButton("Create Project Directory")
        self.create_button.setToolTip(
            "Create the selected folder with the standard project folders,\n"
            "such as 'data' and 'notebooks', and load the project."
        )
        self.load_button = QPushButton("Load Project")
        self.load_button.setToolTip(
            "Set the folders of all tools to the selected project."
        )

        # Action buttons layout
        button_layout = QHBoxLayout()
        button_layout.addWidget(project_select_button)
        button_layout.addWidget(self.create_button)
        button_layout.addWidget(self.load_button)

        # Project selection layout
        project_path_layout = QHBoxLayout()
        project_path_layout.addWidget(project_path_edit)
        project_path_layout.addWidget(project_reveal_button)

        self.project_status_frame = QFrame()
        self.project_status_frame.setFrameShape(QFrame.Shape.StyledPanel)
        project_status_layout = QVBoxLayout(self.project_status_frame)
        project_status_layout.addWidget(self.project_status_label)
        project_status_layout.addWidget(self.active_project_label)
        self.set_active_project(None, False)

        project_selection_layout = QHBoxLayout()
        project_selection_layout.addLayout(project_path_layout)
        project_selection_layout.addWidget(self.project_status_frame)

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
        self.project_select_widget.path_cleared.connect(self.project_path_cleared)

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
