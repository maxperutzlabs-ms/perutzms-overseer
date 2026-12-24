import datetime
import logging
import os
import pathlib
import re
import shutil
import tempfile
import warnings
import zipfile
from collections.abc import Iterable
from typing import cast

import nbconvert.exporters
import nbformat

from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings

logger = logging.getLogger(__name__)


class ProjectArchivistModel:
    """Model for handling project archiving operations."""

    archive_repository: pathlib.Path | None
    archive_path: pathlib.Path | None
    project_path: pathlib.Path | None
    exclusion_patterns_archive: list[str]
    exclusion_patterns_zip: list[str]
    inclusion_folders_zip: list[str]
    settings: ProjectArchivistSettings

    def __init__(self):
        self.archive_repository = None
        self.archive_path = None
        self.project_path = None
        self.exclusion_patterns_archive = []
        self.exclusion_patterns_zip = []
        self.inclusion_folders_zip = []
        self.settings = ProjectArchivistSettings()

    def apply_settings(self, data: dict) -> None:
        self.settings.update_from_dict(data)
        self.exclusion_patterns_archive = self.settings.exclusion_patterns_archive
        self.exclusion_patterns_zip = self.settings.exclusion_patterns_zip
        self.inclusion_folders_zip = self.settings.inclusion_folders_zip
        if self.settings.archive_repository is not None:
            self.archive_repository = pathlib.Path(self.settings.archive_repository)

    def determine_target_folder(self) -> pathlib.Path:
        """Determine the folder for a new archive, without creating it.

        The folder is named like the project. If it exists already, the date and, if
        necessary, a counter are added to the name.

        Raises:
            ValueError: If the project or the destination is not set, or if the archive
                and the project would be in the same folder or one inside the other.
            NotADirectoryError: If the project or the destination is not an existing
                folder.
        """
        if self.project_path is None:
            raise ValueError("No project folder is selected.")
        if self.archive_path is None:
            raise ValueError("No destination folder is selected.")
        for folder in (self.project_path, self.archive_path):
            if not folder.is_dir():
                raise NotADirectoryError(
                    f"The folder {folder} does not exist or cannot be reached."
                )

        project_path = self.project_path.resolve()
        if not project_path.name:
            raise ValueError(
                f"{self.project_path} is a whole drive. Select a project folder."
            )
        target_folder = self.archive_path / project_path.name
        resolved_target = target_folder.resolve()
        if resolved_target.is_relative_to(project_path) or project_path.is_relative_to(
            resolved_target
        ):
            raise ValueError(
                f"The archive folder {target_folder} would overlap with the project"
                f" {self.project_path}. Select a destination outside the project and"
                " its parent folder."
            )
        return _find_unused_folder(target_folder)

    def archive_project(self) -> pathlib.Path:
        """Archive the project into a new folder in the selected destination.

        Returns:
            The folder that contains the archive.
        """
        target_folder = self.determine_target_folder()
        # Set, because determine_target_folder raises an error otherwise
        assert self.project_path is not None

        files_for_archive = _select_files_from_project(
            self.project_path, self.exclusion_patterns_archive
        )
        files_for_zip = _select_files_for_zipping(
            files_for_archive,
            self.project_path,
            self.inclusion_folders_zip,
            self.exclusion_patterns_zip,
        )
        files_for_copy = [f for f in files_for_archive if f not in files_for_zip]
        notebooks_in_archive = _select_notebook_files(files_for_archive)

        logger.info("Copying %d files to %s", len(list(files_for_copy)), target_folder)
        target_folder.mkdir()
        _copy_to_target(self.project_path, target_folder, files_for_copy)
        logger.info("Successfully copied files")

        logger.info("Converting %d notebooks to html.", len(list(notebooks_in_archive)))
        notebook_html_files = _convert_notebook_to_html(notebooks_in_archive)
        logger.info("Moving html notebooks to %s", target_folder)
        _copy_to_target(
            self.project_path, target_folder, notebook_html_files, move_files=True
        )

        logger.info(
            "Zipping %d files, and copying to %s",
            len(list(files_for_zip)),
            target_folder,
        )
        _zip_and_copy_to_target(self.project_path, target_folder, files_for_zip)
        logger.info("Successfully zipped and copied files")
        return target_folder


def _find_unused_folder(folder: pathlib.Path) -> pathlib.Path:
    """Return the folder, or the first dated name next to it that does not exist."""
    if not folder.exists():
        return folder
    dated_folder = folder.with_name(f"{folder.name}_{datetime.date.today()}")
    candidate = dated_folder
    counter = 2
    while candidate.exists():
        candidate = dated_folder.with_name(f"{dated_folder.name}_{counter}")
        counter += 1
    return candidate


def _select_files_from_project(
    project_path: pathlib.Path, exclusion_patterns: list[str]
) -> list[pathlib.Path]:
    """Scan project files to determine which should be archived.

    Args:
        project_path: Root path of the project
        exclusion_patterns: List of regex patterns for files and folders to exclude from
            the archive. Note that the patterns are matched against the relative path of
            a file or folder within the project directory.

    Returns:
        List of Path objects for files that should be included
    """
    compiled_exclusion_patterns = [
        re.compile(pattern) for pattern in exclusion_patterns
    ]

    def should_exclude(file_path: pathlib.Path) -> bool:
        path_str = file_path.as_posix()
        return any(pattern.search(path_str) for pattern in compiled_exclusion_patterns)

    selected_files = []
    for root, dirs, files in os.walk(project_path, topdown=True):
        current_directory = pathlib.Path(root)
        relative_directory = current_directory.relative_to(project_path)
        dirs[:] = [d for d in dirs if not should_exclude(relative_directory / d)]

        for file_name in files:
            if not should_exclude(relative_directory / file_name):
                selected_files.append(current_directory / file_name)

    return selected_files


def _select_notebook_files(file_paths: list[pathlib.Path]) -> list[pathlib.Path]:
    """Select Jupyter notebook files from a list of file paths.

    Args:
        file_paths: List of Path objects for files to process

    Returns:
        List of Path objects for Jupyter notebook files
    """
    notebook_files = []
    for file_path in file_paths:
        if file_path.suffix.lower() == ".ipynb":
            notebook_files.append(file_path)
    return notebook_files


def _select_files_for_zipping(
    file_paths: list[pathlib.Path],
    project_path: pathlib.Path,
    inclusion_folders: list[str],
    exclusion_patterns: list[str],
) -> list[pathlib.Path]:
    """Select files for zipping based on inclusion folders and exclusion patterns.

    Args:
        file_paths: List of Path objects for files to process
        project_path: Root path of the project
        inclusion_folders: List of folders to include, as POSIX path strings
            relative to project_path.
        exclusion_patterns: List of regex patterns for files to exclude

    Returns:
        List of Path objects for files that should be included
    """
    compiled_exclusion_patterns = [
        re.compile(pattern) for pattern in exclusion_patterns
    ]

    def should_exclude(file_path: pathlib.Path) -> bool:
        path_str = file_path.as_posix()
        return any(pattern.search(path_str) for pattern in compiled_exclusion_patterns)

    def should_include(file_path: pathlib.Path) -> bool:
        return any(file_path.is_relative_to(folder) for folder in inclusion_folders)

    selected_files = []
    for file_path in file_paths:
        relative_path = file_path.relative_to(project_path)
        if should_include(relative_path) and not should_exclude(relative_path):
            selected_files.append(file_path)

    return selected_files


def _copy_to_target(
    project_folder: pathlib.Path,
    target_folder: pathlib.Path,
    file_list: Iterable[pathlib.Path],
    move_files: bool = False,
):
    """Copy files from project_folder to target_folder, keeping their relative paths.

    Args:
        project_folder: Path to the source project folder
        target_folder: Path to the folder of this archive
        file_list: List of files to be copied.
        move_files: If True, move files instead of copying them
    """
    for file_path in file_list:
        rel_path = file_path.relative_to(project_folder)
        dest_file_path = target_folder / rel_path
        dest_file_path.parent.mkdir(parents=True, exist_ok=True)
        if not move_files:
            shutil.copy2(file_path, dest_file_path)
        else:
            shutil.move(file_path, dest_file_path)


def _zip_and_copy_to_target(
    project_folder: pathlib.Path,
    target_folder: pathlib.Path,
    file_list: Iterable[pathlib.Path],
):
    """Create a zip file from file_list, named like target_folder, and copy it there.

    Args:
        project_folder: Path to the source project folder
        target_folder: Path to the folder of this archive
        file_list: List of files to be copied.
    """
    zip_file_name = f"{target_folder.name}.zip"
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = pathlib.Path(temp_dir)
        temp_zip_file_path = temp_dir_path / zip_file_name

        with zipfile.ZipFile(temp_zip_file_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for file_path in file_list:
                rel_path = file_path.relative_to(project_folder)
                zipf.write(file_path, arcname=rel_path)

        shutil.copy2(temp_zip_file_path, target_folder / zip_file_name)


def _convert_notebook_to_html(notebook_paths: list[pathlib.Path]) -> list[pathlib.Path]:
    """Convert Jupyter notebooks to HTML files, with the modification time as suffix."""
    html_paths = []
    for notebook_path in notebook_paths:
        with open(notebook_path) as open_notebook_file:
            notebook = cast(
                nbformat.NotebookNode,
                nbformat.read(open_notebook_file, as_version=4),
            )

        html_exporter = nbconvert.exporters.HTMLExporter()
        with warnings.catch_warnings():
            warnings.simplefilter("ignore", UserWarning)
            html_output, _ = html_exporter.from_notebook_node(notebook)

        timestamp = notebook_path.stat().st_mtime
        notebook_name = notebook_path.stem
        suffix = datetime.datetime.fromtimestamp(timestamp).strftime("%Y%m%d-%H%M%S")
        html_filepath = notebook_path.parent / f"{notebook_name}_{suffix}.html"

        with open(html_filepath, "w") as open_html_file:
            open_html_file.write(html_output)
        html_paths.append(html_filepath)
    return html_paths
