import logging
import pathlib
from typing import TypeGuard

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.project_archivist.model import (
    ProjectArchivistModel,
    create_archive,
)
from perutzms_overseer.apps.project_archivist.view import ProjectArchivistView

logger = logging.getLogger(__name__)


class ProjectArchivistPresenter(AppPresenterInterface[ProjectArchivistView]):
    """Presenter for the Project Archivist app."""

    model: ProjectArchivistModel
    view: ProjectArchivistView

    def __init__(self):
        self.model = ProjectArchivistModel()
        self.view = ProjectArchivistView()
        self._setup_view_connections()

    def apply_settings(self, settings: dict) -> None:
        """Apply settings to the presenter."""
        self.model.apply_settings(settings)
        if self.model.archive_repository is not None:
            self.view.set_default_destination(self.model.archive_repository)

    def update_project_path(self, path: pathlib.Path):
        """Update the project path from outside the module."""
        if not path.is_dir():
            raise FileNotFoundError(f"Project folder not found: {path}")
        # Reset the selected archive path to nothing when a new project is activated.
        if self.model.project_path != path:
            self.model.archive_path = None
            self.view.set_destination(None)

        self._update_project_path(path)

    def _update_archive_path(self, path: pathlib.Path):
        """Update the archive path, to be used from within this module."""
        if not path.exists():
            return
        self.model.archive_path = path
        self.view.set_destination(path)
        self._update_archive_button()

    def _update_project_path(self, path: pathlib.Path):
        """Update the project path, to be used from within this module."""
        self.model.project_path = path
        self.view.set_project(path)
        self._update_archive_button()

    def _update_archive_button(self):
        """Allow archiving only if the project and the destination are set."""
        self.view.set_archive_enabled(
            self.model.project_path is not None and self.model.archive_path is not None
        )

    def _on_create_archive_requested(self):
        """Handle archive creation request."""
        if not self._path_is_valid(self.model.project_path):
            logger.warning("No valid project path selected")
            self.view.show_error("No valid project path selected.")
            return
        if not self._path_is_valid(self.model.archive_path):
            logger.warning("No valid destination path selected")
            self.view.show_error("No valid destination path selected.")
            return

        logger.info("Archiving project, this may take a while")
        self.view.show_info("Archiving project, this may take a while.")
        try:
            archive_folder = create_archive(self.model.scan_project())
        except Exception as e:
            logger.error("An error occurred while archiving the project", exc_info=True)
            self.view.show_error(f"An error occurred while archiving the project:\n{e}")
        else:
            logger.info("Project successfully archived at: %s", archive_folder)
            self.view.show_info(f"Project successfully archived at: {archive_folder}")

    def _setup_view_connections(self):
        """Set up signal connections from view to presenter."""
        self.view.create_archive_requested.connect(self._on_create_archive_requested)
        self.view.project_selected.connect(self._update_project_path)
        self.view.destination_selected.connect(self._update_archive_path)

    def _path_is_valid(self, path: pathlib.Path | None) -> TypeGuard[pathlib.Path]:
        if path is None:
            return False
        return path.exists()
