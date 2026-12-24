import copy
import logging
import pathlib
import threading
from collections.abc import Callable
from dataclasses import dataclass
from typing import TypeGuard

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.project_archivist.model import (
    ArchiveCancelledError,
    ArchivePlan,
    ProgressCallback,
    ProjectArchivistModel,
    ProjectFile,
    create_archive,
    delete_incomplete_folder,
    describe_skipped_content,
    format_size,
    has_incomplete_folder,
    is_incomplete_folder_finished,
)
from perutzms_overseer.apps.project_archivist.view import ProjectArchivistView
from perutzms_overseer.widgets.worker import run_in_background

logger = logging.getLogger(__name__)


class ProjectArchivistPresenter(AppPresenterInterface[ProjectArchivistView]):
    """Presenter for the Project Archivist app."""

    model: ProjectArchivistModel
    view: ProjectArchivistView
    # Exists while a project is scanned or archived, and is set to cancel this
    _cancel_event: threading.Event | None
    _running_project_name: str
    # True from the confirmation of the user until the archiving has ended
    _is_archiving: bool

    def __init__(self):
        self.model = ProjectArchivistModel()
        self.view = ProjectArchivistView()
        self._cancel_event = None
        self._running_project_name = ""
        self._is_archiving = False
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

    def confirm_close(self) -> bool:
        """Ask before a running archiving is cancelled because the app closes.

        A scan is cancelled without a question, because it has not written anything.
        """
        is_cancelled = self._cancel_event is not None and self._cancel_event.is_set()
        if (
            self._is_archiving
            and not is_cancelled
            and not self.view.confirm_close(
                f"The project {self._running_project_name!r} is being archived. If you"
                " close the app now, the archive stays unfinished, and you have to"
                " archive the project again."
            )
        ):
            return False
        self._on_cancel_requested()
        return True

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
        """Allow archiving if both paths are set and no archiving is running."""
        self.view.set_archive_enabled(
            self._cancel_event is None
            and self.model.project_path is not None
            and self.model.archive_path is not None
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

        self._cancel_event = threading.Event()
        self._running_project_name = self.model.project_path.name
        self._update_archive_button()
        self._show_progress("Scanning the project", 0, 0)
        # Copied, because the user can select another project during the scan
        model = copy.copy(self.model)
        is_cancelled = self._cancel_event.is_set
        run_in_background(
            self.view,
            lambda report_progress: _prepare_archiving(model, is_cancelled),
            self._on_prepared,
            self._on_failed,
            self._show_progress,
        )

    def _on_prepared(self, prepared: _PreparedArchiving):
        """Ask the user to confirm the archiving, and start it."""
        assert self._cancel_event is not None
        is_cancelled = self._cancel_event.is_set
        if is_cancelled() or not self.view.confirm_archiving(
            prepared.confirmation_text, prepared.details
        ):
            self._on_failed(ArchiveCancelledError())
            return

        self._is_archiving = True
        plan = prepared.plan

        def archive(report_progress: ProgressCallback) -> pathlib.Path:
            if is_cancelled():
                raise ArchiveCancelledError
            if prepared.replaces_incomplete:
                logger.info("Deleting %s", plan.incomplete_folder)
                report_progress("Deleting the unfinished archive", 0, 0)
                delete_incomplete_folder(plan)
            return create_archive(plan, report_progress, is_cancelled)

        logger.info("Archiving project, this may take a while")
        run_in_background(
            self.view,
            archive,
            self._on_archived,
            lambda error: self._on_failed(error, plan.incomplete_folder),
            self._show_progress,
        )

    def _on_archived(self, archive_folder: pathlib.Path):
        message = f"Project successfully archived at: {archive_folder}"
        logger.info(message)
        self._end_task(message)
        self.view.show_info(message)

    def _on_failed(
        self, error: Exception, incomplete_folder: pathlib.Path | None = None
    ):
        """Report an error or that the user has cancelled.

        Args:
            error: The error that stopped the task.
            incomplete_folder: Folder of the unfinished archive. If None (default),
                the user had not confirmed the archiving yet.
        """
        if isinstance(error, ArchiveCancelledError):
            message = "Archiving was cancelled."
            if incomplete_folder is not None and incomplete_folder.exists():
                message += f" The unfinished archive stays in {incomplete_folder}"
            logger.info(message)
            self._end_task(message)
        else:
            logger.error(
                "An error occurred while archiving the project", exc_info=error
            )
            self._end_task("Archiving failed.")
            self.view.show_error(
                f"An error occurred while archiving the project:\n{error}"
            )

    def _end_task(self, status: str):
        self._cancel_event = None
        self._is_archiving = False
        self.view.end_progress(status)
        self._update_archive_button()

    def _show_progress(self, stage: str, done: int, total: int):
        # Progress sent before the task has noticed that it is cancelled
        if self._cancel_event is None or self._cancel_event.is_set():
            return
        self.view.show_progress(f"{self._running_project_name}: {stage}", done, total)

    def _on_cancel_requested(self):
        if self._cancel_event is not None and not self._cancel_event.is_set():
            logger.info("Cancelling")
            self._cancel_event.set()
            self.view.show_cancelling()

    def _setup_view_connections(self):
        """Set up signal connections from view to presenter."""
        self.view.create_archive_requested.connect(self._on_create_archive_requested)
        self.view.cancel_requested.connect(self._on_cancel_requested)
        self.view.project_selected.connect(self._update_project_path)
        self.view.destination_selected.connect(self._update_archive_path)

    def _path_is_valid(self, path: pathlib.Path | None) -> TypeGuard[pathlib.Path]:
        if path is None:
            return False
        return path.exists()


@dataclass(frozen=True)
class _PreparedArchiving:
    """Everything that is needed to ask the user before the archiving starts."""

    plan: ArchivePlan
    replaces_incomplete: bool
    confirmation_text: str
    details: str


def _prepare_archiving(
    model: ProjectArchivistModel, is_cancelled: Callable[[], bool]
) -> _PreparedArchiving:
    """Scan the project and describe the archiving. This can be slow."""
    plan = model.scan_project(is_cancelled)
    # Checked only once, so that a folder is never deleted without being mentioned in
    # the confirmation
    replaces_incomplete = has_incomplete_folder(plan)
    return _PreparedArchiving(
        plan=plan,
        replaces_incomplete=replaces_incomplete,
        confirmation_text=_create_confirmation_text(plan, replaces_incomplete),
        details="\n".join(describe_skipped_content(plan)),
    )


def _create_confirmation_text(plan: ArchivePlan, replaces_incomplete: bool) -> str:
    """Describe what the archiving will do, for the user to confirm it."""

    def describe_files(files: list[ProjectFile]) -> str:
        return f"{len(files)} ({format_size(sum(file.size for file in files))})"

    paragraphs = [
        f"Project: {plan.project_path}\nArchive: {plan.target_folder}",
        f"Files to copy: {describe_files(plan.files_to_copy)}\n"
        f"Files to zip: {describe_files(plan.files_to_zip)}\n"
        f"Skipped files: {len(plan.skipped_files)}\n"
        f"Skipped folders: {len(plan.skipped_folders)}",
    ]
    default_folder = plan.target_folder.with_name(plan.project_path.resolve().name)
    if plan.target_folder != default_folder:
        paragraphs.append(
            f"The folder {default_folder} exists already and will be kept. The new"
            " archive therefore gets another name."
        )
    if replaces_incomplete:
        if is_incomplete_folder_finished(plan):
            paragraphs.append(
                f"WARNING: The folder {plan.incomplete_folder} of an earlier run will"
                " be deleted. It contains a complete archive that only could not be"
                " renamed. To keep it, cancel and rename the folder to"
                f" {plan.target_folder.name} yourself."
            )
        else:
            paragraphs.append(
                f"The unfinished archive {plan.incomplete_folder} of an earlier run"
                " will be deleted. Cancel if somebody else is archiving this project"
                " right now."
            )
    return "\n\n".join(paragraphs)
