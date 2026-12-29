import logging
import pathlib
from typing import TypeGuard

import requests

from perutzms_overseer.apps.fasta_manager.model import FastaManagerModel
from perutzms_overseer.apps.fasta_manager.view import FastaManagerView
from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.domain.files import copy_files

logger = logging.getLogger(__name__)


class FastaManagerPresenter(AppPresenterInterface[FastaManagerView]):
    view: FastaManagerView
    model: FastaManagerModel

    def __init__(self):
        self.view = FastaManagerView()
        self.model = FastaManagerModel()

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
        _destination_directory = path / self.model.root_directory_fasta_subdir
        if not _destination_directory.is_dir():
            _destination_directory = path
        if self.model.destination_directory == _destination_directory:
            # Loading the same project again repeats a scan that failed before
            self._scan_destination_directory()
        else:
            self._update_destination(_destination_directory)

    def get_project_subfolder(self) -> str:
        return self.model.root_directory_fasta_subdir

    def _setup_view_connections(self):
        self.view.destination_selected.connect(self._update_destination)
        self.view.repository_files_selected.connect(self._copy_files_from_repository)
        self.view.destination_scan_button.clicked.connect(
            self._scan_destination_directory
        )
        self.view.add_contaminants_button.clicked.connect(
            self._download_contaminants_from_github
        )
        self.view.combine_fasta.connect(self._create_combined_fasta_without_decoy)
        self.view.combine_fasta_fragpipe.connect(self._create_combined_fasta_with_decoy)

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

        # Empty the list first, so that a failed scan cannot leave the old files in it
        self.model.set_destination_directory(path)
        self.view.set_fasta_files({})
        self.view.set_destination(path)
        self._scan_destination_directory()

    def _update_repository_path(self, path: pathlib.Path | None):
        if not self._path_is_valid(path):
            logger.warning("The repository path is not valid: %s", path)
            return
        self.model.fasta_repository_path = path
        self.view.set_repository_path(path)

    def _scan_destination_directory(self):
        """Scan the destination directory for FASTA files and update the view."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return

        self._update_file_list()

    def _update_file_list(self, combined_file: pathlib.Path | None = None):
        """Scan for FASTA files and list them, keeping the existing tick marks.

        New files are ticked, except files with decoy entries.

        Args:
            combined_file: The combined file that was just created or replaced. It is
                not ticked, also if it was before.
        """
        self.model.update_fasta_files_in_destination()
        previous_tick_marks = self.view.get_tick_marks()
        # The destination can be a relative path, but the save dialog returns a full one
        if combined_file is not None:
            combined_file = combined_file.resolve()
        tick_marks = {}
        for file in self.model.fasta_files_in_destination:
            if file.resolve() == combined_file:
                tick_marks[file.name] = False
            else:
                has_decoys = file in self.model.fasta_files_with_decoys
                tick_marks[file.name] = previous_tick_marks.get(
                    file.name, not has_decoys
                )
        self.view.set_fasta_files(tick_marks)

    def _download_contaminants_from_github(self):
        """Download the contaminants FASTA file from GitHub to the destination."""
        url = self.model.contaminants_url
        if url is None:
            logger.warning("No contaminants FASTA file URL set")
            self.view.show_error("No contaminants FASTA file URL set!")
            return
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return
        if self.model.contaminants_exist_in_destination():
            logger.warning("Contaminants file already exists in destination folder")
            self.view.show_info(
                "Contaminants file already exists in destination folder."
            )
            return
        try:
            self.model.download_contaminants_from_github()
        except requests.exceptions.HTTPError as error:
            if error.response is not None and error.response.status_code == 404:
                message = (
                    f"The contaminants file was not found at {url!r}. "
                    "Check 'contaminants_github_url' in the settings."
                )
            else:
                status = (
                    error.response.status_code
                    if error.response is not None
                    else "unknown"
                )
                message = (
                    f"Could not download the contaminants file from {url!r} "
                    f"(HTTP {status}). Check 'contaminants_github_url' in the "
                    "settings or try again later."
                )
            log_detail = message
        except (requests.exceptions.Timeout, requests.exceptions.ConnectionError) as e:
            message = (
                "The connection failed or timed out while downloading the "
                f"contaminants file from {url!r}. Check your network connection "
                "and try again."
            )
            log_detail = f"{message} ({e})"
        except requests.exceptions.RequestException as error:
            message = (
                f"Could not download the contaminants file from {url!r}: {error}. "
                "Check 'contaminants_github_url' in the settings."
            )
            log_detail = message
        except OSError as error:
            reason = error.strerror or str(error)
            message = (
                "Could not save the contaminants file to "
                f"{str(self.model.destination_directory)!r}: {reason}"
            )
            log_detail = message
        else:
            self._scan_destination_directory()
            return
        logger.error("%s", log_detail)
        self.view.show_error(message)

    def _copy_files_from_repository(self, file_paths: list[pathlib.Path]):
        """Copy files from the repository to the destination directory."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return

        report = copy_files(file_paths, self.model.destination_directory)
        self._scan_destination_directory()
        # The list shows the copied files, so a message is only needed for the others
        if report.not_copied:
            self.view.show_error(report.summarize())

    def _create_combined_fasta_with_decoy(self, filename: str):
        """Combine selected FASTA files and add decoy entries."""
        self._create_combined_fasta(filename, add_decoy=True)

    def _create_combined_fasta_without_decoy(self, filename: str):
        """Combine selected FASTA files into a single file without decoy entries."""
        self._create_combined_fasta(filename, add_decoy=False)

    def _create_combined_fasta(self, filename: str, *, add_decoy: bool) -> None:
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return
        selected_files = self.view.get_selected_files()
        try:
            dropped_duplicates = self.model.combine_fasta(
                selected_files, filename, add_decoy=add_decoy
            )
        except (ValueError, OSError) as error:
            logger.error("Could not create combined FASTA file %r: %s", filename, error)
            self.view.show_error(str(error))
            return
        label = (
            "Combined FASTA file with decoys created"
            if add_decoy
            else "Combined FASTA file created"
        )
        if dropped_duplicates:
            message = f"{label}. Dropped {dropped_duplicates} identical duplicate(s)."
        else:
            message = f"{label}."
        logger.info("%s (%s)", message, filename)
        self._update_file_list(
            combined_file=self.model.destination_directory / filename
        )
        self.view.show_info(message)

    def _path_is_valid(self, path: pathlib.Path | None) -> TypeGuard[pathlib.Path]:
        """Check if a path is valid and exists."""
        if path is None:
            return False
        return path.exists()


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    qt_application = QApplication(sys.argv)

    main_app = FastaManagerPresenter()

    settings = {
        "regex_pattern": r"(?i).*\.fasta$",
        "fasta_subdirectory": "data/fasta",
        "contaminants_github_url": "https://raw.githubusercontent.com/maxperutzlabs-ms/perutz-ms-contaminants/refs/heads/main/contaminants_2023_03.fasta",
    }
    main_app.apply_settings(settings)
    main_app.update_project_path(pathlib.Path("D:/TESTING_WITH_A_LONG_NAME"))
    main_app.view.show()

    qt_application.exec()
