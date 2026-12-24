import logging
import pathlib
from typing import TypeGuard

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.notebook_manager.model import NotebookManagerModel
from perutzms_overseer.apps.notebook_manager.view import NotebookManagerView

logger = logging.getLogger(__name__)


class NotebookManagerPresenter(AppPresenterInterface[NotebookManagerView]):
    view: NotebookManagerView
    model: NotebookManagerModel

    def __init__(self):
        self.view = NotebookManagerView()
        self.model = NotebookManagerModel()

        self._setup_view_connections()

    def apply_settings(self, settings: dict) -> None:
        self.model.apply_settings(settings)
        if self.model.settings.repository_path is not None:
            self._update_repository_path(
                pathlib.Path(self.model.settings.repository_path)
            )

    def update_project_path(self, path: pathlib.Path):
        if not path.is_dir():
            raise FileNotFoundError(f"Project folder not found: {path}")
        _destination_directory = path / self.model.root_directory_notebook_subdir
        if not _destination_directory.is_dir():
            _destination_directory = path
        self._update_destination(_destination_directory)

    def _setup_view_connections(self):
        self.view.destination_selected.connect(self._update_destination)
        self.view.repository_files_selected.connect(self._copy_files_from_repository)

    def _update_destination(self, path: pathlib.Path):
        if not path.exists():
            logger.warning("Selected directory does not exist: %s", path)
            self.view.show_error("Selected directory does not exist")
            return
        if not path.is_dir():
            logger.warning("Selected path is not a directory: %s", path)
            self.view.show_error("Selected path is not a directory")
            return
        if self.model.destination_directory == path:
            return

        self.model.destination_directory = path
        self.view.set_destination(self.model.destination_directory)

    def _update_repository_path(self, path: pathlib.Path | None):
        if not self._path_is_valid(path):
            logger.warning("The repository path is not valid: %s", path)
            return
        self.model.notebook_repository = path
        self.view.set_repository_path(path)

    def _copy_files_from_repository(self, file_paths: list[pathlib.Path]):
        """Copy a file from the repository to the destination directory."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return

        _copied_file_names = []
        for file_path in file_paths:
            if not self._path_is_valid(file_path):
                logger.warning("Selected file does not exist: %s", file_path)
                self.view.show_error(f"Selected file does not exist: {file_path}")
                return

            try:
                self.model.copy_file_from_repository(file_path)
                _copied_file_names.append(file_path.name)
            except FileExistsError as error:
                logger.warning("File already exists, skipping copy: %s", error)
                self.view.show_info(str(error))

        _file_names_str = ", ".join(_copied_file_names)
        logger.info("Notebooks copied to destination: %s", _file_names_str)
        self.view.show_info(f"Notebooks copied to destination:\n{_file_names_str}")

    def _path_is_valid(self, path: pathlib.Path | None) -> TypeGuard[pathlib.Path]:
        """Check if a path is valid and exists."""
        if path is None:
            return False
        return path.exists()


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    qt_application = QApplication(sys.argv)

    main_app = NotebookManagerPresenter()
    main_app.apply_settings({"notebook_subdirectory": "notebooks"})
    main_app.update_project_path(pathlib.Path("D:/TESTING_WITH_A_LONG_NAME"))
    main_app.view.show()

    qt_application.exec()
