import logging
import pathlib
from collections.abc import Callable

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.project_manager.model import ProjectManagerModel
from perutzms_overseer.apps.project_manager.view import ProjectManagerView

logger = logging.getLogger(__name__)


class ProjectManagerPresenter(AppPresenterInterface[ProjectManagerView]):
    view: ProjectManagerView
    model: ProjectManagerModel
    _on_project_loaded: Callable[[pathlib.Path], bool]

    def __init__(self):
        self.view = ProjectManagerView()
        self.model = ProjectManagerModel()
        self._on_project_loaded = lambda x: True

        self._setup_view_connections()

    def apply_settings(self, settings: dict): ...

    def update_project_path(self, path: pathlib.Path):
        self.model.project_path = path
        self.view.set_project_path(self.model.project_path)

    def connect_on_project_loaded(self, callback: Callable[[pathlib.Path], bool]):
        """Connect callback to project activation.

        Args:
            callback: Function that loads the project into the tools. If it returns
                False, the previous project stays the active one.
        """
        self._on_project_loaded = callback

    def _setup_view_connections(self):
        self.view.project_path_selected.connect(self.update_project_path)
        self.view.create_project_requested.connect(self._create_project)
        self.view.load_project_requested.connect(self._load_project)

    def _create_project(self):
        if self.model.project_path is None:
            return
        try:
            self.model.create_project()
            logger.info("Project structure created at: %s", self.model.project_path)
            self.view.show_info(
                f"Project structure created at:\n{self.model.project_path.as_posix()}"
            )
        except Exception as e:
            logger.error("Failed to create project structure: %s", e, exc_info=True)
            self.view.show_error(f"Failed to create project structure:\n{str(e)}")

    def _load_project(self):
        project_path = self.model.project_path
        logger.debug("Loading project path: %s", project_path)
        if project_path is None or not project_path.is_dir():
            logger.warning(
                "Cannot load project, invalid project path selected: %s", project_path
            )
            self.view.show_error("Cannot load project, invalid project path selected")
            return
        if self._on_project_loaded(project_path):
            self.view.set_active_project_label_text(f"<b>{project_path.name}</b>")


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    qt_application = QApplication(sys.argv)

    main_app = ProjectManagerPresenter()

    main_window = ProjectManagerPresenter()
    main_app.update_project_path(pathlib.Path("D:/TESTING_WITH_A_LONG_NAME"))
    main_app.view.show()

    qt_application.exec()
