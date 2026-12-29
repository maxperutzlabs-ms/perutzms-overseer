from __future__ import annotations

import logging
import pathlib
from collections.abc import Callable
from enum import Enum

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.project_manager.model import ProjectManagerModel
from perutzms_overseer.apps.project_manager.view import ProjectManagerView

logger = logging.getLogger(__name__)


class ProjectLoadStatus(Enum):
    """Outcome of loading a project into the tools."""

    LOADED = "loaded"
    PARTIAL = "partial"
    FAILED = "failed"


class ProjectManagerPresenter(AppPresenterInterface[ProjectManagerView]):
    view: ProjectManagerView
    model: ProjectManagerModel
    _on_project_loaded: Callable[[pathlib.Path], ProjectLoadStatus]

    def __init__(self):
        self.view = ProjectManagerView()
        self.model = ProjectManagerModel()
        self._loaded_project_path: pathlib.Path | None = None
        self._on_project_loaded = lambda x: ProjectLoadStatus.LOADED

        self._setup_view_connections()

    def apply_settings(self, settings: dict): ...

    def update_project_path(self, path: pathlib.Path):
        self.model.project_path = path
        self.view.set_project_path(self.model.project_path)
        self._update_active_project_display()

    def connect_on_project_loaded(
        self, callback: Callable[[pathlib.Path], ProjectLoadStatus]
    ):
        """Connect callback to project activation.

        Args:
            callback: Function that loads the project into the tools. It must show
                the error itself unless it returns `ProjectLoadStatus.LOADED`. If it
                returns `ProjectLoadStatus.FAILED`, the previous project stays the
                active one.
        """
        self._on_project_loaded = callback

    def _setup_view_connections(self):
        self.view.project_path_selected.connect(self.update_project_path)
        self.view.project_path_cleared.connect(self._clear_project_path)
        self.view.create_project_requested.connect(self._create_project)
        self.view.load_project_requested.connect(self._load_project)

    def _clear_project_path(self):
        self.model.project_path = None
        self._update_active_project_display()

    def _update_active_project_display(self):
        selection_differs = (
            self._loaded_project_path is not None
            and self.model.project_path is not None
            and self.model.project_path != self._loaded_project_path
        )
        self.view.set_active_project(self._loaded_project_path, selection_differs)

    def _create_project(self):
        project_path = self._get_absolute_project_path("create")
        if project_path is None:
            return
        try:
            if project_path.is_dir() and any(project_path.iterdir()):
                should_add = self.view.confirm_add_folders(
                    f"The folder {project_path.as_posix()!r} already exists and is "
                    "not empty.\n\nAdd the project folders to it and load it? "
                    "Existing files and folders are not changed."
                )
                if not should_add:
                    logger.info(
                        "Project creation cancelled for non-empty folder: %s",
                        project_path,
                    )
                    return
            self.model.create_project()
            logger.info("Project structure created at: %s", project_path)
        except Exception as e:
            logger.error("Failed to create project structure: %s", e, exc_info=True)
            self.view.show_error(f"Failed to create project structure:\n{str(e)}")
            return
        if self._load_project() is ProjectLoadStatus.LOADED:
            self.view.show_info(
                f"Project structure created and loaded:\n{project_path.as_posix()}"
            )

    def _load_project(self) -> ProjectLoadStatus:
        project_path = self._get_absolute_project_path("load")
        if project_path is None:
            return ProjectLoadStatus.FAILED
        logger.debug("Loading project path: %s", project_path)
        if not project_path.is_dir():
            logger.warning(
                "Cannot load project, invalid project path selected: %s", project_path
            )
            self.view.show_error(
                f"Cannot load project: {project_path.as_posix()!r} is not an existing "
                "folder."
            )
            return ProjectLoadStatus.FAILED
        status = self._on_project_loaded(project_path)
        if status is not ProjectLoadStatus.FAILED:
            self._loaded_project_path = project_path
            self._update_active_project_display()
        return status

    def _get_absolute_project_path(self, action: str) -> pathlib.Path | None:
        """Return the selected project path if it is set and absolute, else warn."""
        project_path = self.model.project_path
        if project_path is None:
            logger.warning("Cannot %s project, no project path selected.", action)
            self.view.show_error(
                "No project folder selected. Select or enter a folder path first."
            )
            return None
        if not project_path.is_absolute():
            logger.warning(
                "Cannot %s project, path is not absolute: %s", action, project_path
            )
            self.view.show_error(
                f"The project path {project_path.as_posix()!r} is not a full path. "
                "Enter it with the drive and without quotes, for example "
                "'D:/projects/my_project'."
            )
            return None
        return project_path


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    qt_application = QApplication(sys.argv)

    main_app = ProjectManagerPresenter()

    main_window = ProjectManagerPresenter()
    main_app.update_project_path(pathlib.Path("D:/TESTING_WITH_A_LONG_NAME"))
    main_app.view.show()

    qt_application.exec()
