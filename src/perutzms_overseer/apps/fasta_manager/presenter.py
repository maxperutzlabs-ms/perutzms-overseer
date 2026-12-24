import logging
import pathlib
import re
from typing import TypeGuard

from perutzms_overseer.apps.fasta_manager.model import FastaManagerModel
from perutzms_overseer.apps.fasta_manager.view import FastaManagerView
from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.domain.github import github_file_exists

logger = logging.getLogger(__name__)


class FastaManagerPresenter(AppPresenterInterface[FastaManagerView]):
    view: FastaManagerView
    model: FastaManagerModel

    def __init__(self):
        self.view = FastaManagerView()
        self.model = FastaManagerModel()

        self._setup_view_connections()
        self._setup_view_attributes()

    def apply_settings(self, settings: dict) -> None:
        self.model.apply_settings(settings)
        self._update_regex(self.model.settings.regex_pattern)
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

    def _setup_view_connections(self):
        self.view.destination_selected.connect(self._update_destination)
        self.view.regex_changed.connect(self._update_regex)
        self.view.repository_files_selected.connect(self._copy_files_from_repository)
        self.view.destination_scan_button.clicked.connect(
            self._scan_destination_directory
        )
        self.view.add_contaminants_button.clicked.connect(
            self._download_contaminants_from_github
        )
        self.view.combine_fasta.connect(self._create_combined_fasta_without_decoy)
        self.view.combine_fasta_fragpipe.connect(self._create_combined_fasta_with_decoy)

    def _setup_view_attributes(self):
        self._update_regex(self.model.regex_pattern)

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
        self.view.set_fasta_files(self.model.fasta_files_in_destination)
        self.view.set_destination(path)
        self._scan_destination_directory()

    def _update_regex(self, regex_pattern: str):
        """Use a new pattern, or keep the current one if the new one is invalid."""
        try:
            self.model.set_regex_pattern(regex_pattern)
        except re.error as error:
            logger.warning("Invalid regex %r ignored: %s", regex_pattern, error)
            # Restore the text first: the dialog takes the focus from the text field,
            # which can report its text again
            self.view.set_regex(self.model.regex_pattern)
            self.view.show_error(
                f"{regex_pattern!r} is not a valid regular expression: {error}.\n\n"
                f"The previous one is still used: {self.model.regex_pattern}\n\n"
                r"Example that selects all files ending with .fasta: .*\.fasta$"
            )
            return
        self.view.set_regex(self.model.regex_pattern)

    def _update_repository_path(self, path: pathlib.Path | None):
        if not self._path_is_valid(path):
            return
        self.model.fasta_repository_path = path
        self.view.set_repository_path(path)

    def _scan_destination_directory(self):
        """Scan the destination directory for FASTA files and update the view."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return

        _previous_fasta_files = list(self.model.fasta_files_in_destination)
        self.model.update_fasta_files_in_destination()
        if set(_previous_fasta_files) == set(self.model.fasta_files_in_destination):
            return
        self.view.set_fasta_files(self.model.fasta_files_in_destination)

    def _download_contaminants_from_github(self):
        """Download the contaminants FASTA file from GitHub to the destination."""
        if self.model.contaminants_url is None:
            logger.warning("No contaminants FASTA file URL set")
            self.view.show_error("No contaminants FASTA file URL set!")
            return
        elif not github_file_exists(self.model.contaminants_url):
            logger.error(
                "Contaminants FASTA file not accessible on GitHub: %s",
                self.model.contaminants_url,
            )
            self.view.show_error("Contaminants FASTA file not accessible on GitHub")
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
        self.model.download_contaminants_from_github()
        self._scan_destination_directory()

    def _copy_files_from_repository(self, file_paths: list[pathlib.Path]):
        """Copy a file from the repository to the destination directory."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return

        for file_path in file_paths:
            if not self._path_is_valid(file_path):
                logger.warning("Selected file does not exist: %s", file_path)
                self.view.show_error(f"Selected file does not exist: {file_path}")
                return

            try:
                self.model.copy_file_from_repository(file_path)
            except FileExistsError as error:
                logger.warning("File already exists, skipping copy: %s", error)
                self.view.show_info(str(error))
            finally:
                self._scan_destination_directory()

    def _create_combined_fasta_with_decoy(self, filename: str):
        """Combine selected FASTA files and add decoy entries."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return
        selected_files = self.view.get_selected_files()
        self.model.combine_fasta(selected_files, filename, add_decoy=True)
        logger.info("Combined FASTA file with decoys created: %s", filename)
        self.view.show_info("Combined FASTA file with decoys created.")

    def _create_combined_fasta_without_decoy(self, filename: str):
        """Combine selected FASTA files into a single file without decoy entries."""
        if not self._path_is_valid(self.model.destination_directory):
            logger.warning("Destination directory not set or does not exist")
            self.view.show_error("Destination directory not set or does not exist")
            return
        selected_files = self.view.get_selected_files()
        self.model.combine_fasta(selected_files, filename, add_decoy=False)
        logger.info("Combined FASTA file created: %s", filename)
        self.view.show_info("Combined FASTA file created.")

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
