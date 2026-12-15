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

from perutz_ms_overseer.apps.project_archivist.settings import ProjectArchivistSettings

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

    def archive_project(self):
        """Create and prepare the archive directory."""
        archive_path = self.archive_path
        if archive_path is None or not archive_path.exists():
            raise ValueError("Archive path not set or does exist")
        if not self.project_path:
            raise ValueError("Project path not set")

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

        logger.info("Copying %d files to %s", len(list(files_for_copy)), archive_path)
        _copy_to_destination(self.project_path, archive_path, files_for_copy)
        logger.info("Successfully copied files")

        logger.info("Converting %d notebooks to html.", len(list(notebooks_in_archive)))
        notebook_html_files = _convert_notebook_to_html(notebooks_in_archive)
        logger.info("Moving html notebooks to %s", archive_path)
        _copy_to_destination(
            self.project_path, archive_path, notebook_html_files, move_files=True
        )

        logger.info(
            "Zipping %d files, and copying to %s",
            len(list(files_for_zip)),
            archive_path,
        )
        _zip_and_copy_to_destination(self.project_path, archive_path, files_for_zip)
        logger.info("Successfully zipped and copied files")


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
        inclusion_folders: List of Path objects for folders to include, relative to
            project_path.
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
        for folder in inclusion_folders:
            if file_path.as_posix().startswith(str(folder)):
                return True
        return False

    selected_files = []
    for file_path in file_paths:
        relative_path = file_path.relative_to(project_path)
        if should_include(relative_path) and not should_exclude(relative_path):
            selected_files.append(file_path)

    return selected_files


def _copy_to_destination(
    project_folder: pathlib.Path,
    destination: pathlib.Path,
    file_list: Iterable[pathlib.Path],
    move_files: bool = False,
):
    """Copy files from project_folder to destination/project_folder.

    Args:
        project_folder: Path to the source project folder
        destination: Path to the destination folder (without project name)
        file_list: List of files to be copied.
        move_files: If True, move files instead of copying them
    """
    project_name = project_folder.name
    dest_project_folder = destination / project_name
    dest_project_folder.mkdir(parents=True, exist_ok=True)

    for file_path in file_list:
        rel_path = file_path.relative_to(project_folder)
        dest_file_path = dest_project_folder / rel_path
        dest_file_path.parent.mkdir(parents=True, exist_ok=True)
        if not move_files:
            shutil.copy2(file_path, dest_file_path)
        else:
            shutil.move(file_path, dest_file_path)

    return dest_project_folder


def _zip_and_copy_to_destination(
    project_folder: pathlib.Path,
    destination: pathlib.Path,
    file_list: Iterable[pathlib.Path],
):
    """Create a zip file from file_list and copy it to destination/project_folder_name.

    Args:
        project_folder: Path to the source project folder
        destination: Path to the destination folder (without project name)
        file_list: List of files to be copied.
    """
    project_name = project_folder.name
    zip_file_name = f"{project_name}.zip"
    dest_project_folder = destination / project_name
    dest_zip_file_path = dest_project_folder / zip_file_name

    dest_project_folder.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory() as temp_dir:
        temp_dir_path = pathlib.Path(temp_dir)
        temp_zip_file_path = temp_dir_path / zip_file_name

        with zipfile.ZipFile(temp_zip_file_path, "w", zipfile.ZIP_DEFLATED) as zipf:
            for file_path in file_list:
                rel_path = file_path.relative_to(project_folder)
                zipf.write(file_path, arcname=rel_path)

        dest_project_folder = destination / project_name
        dest_project_folder.mkdir(parents=True, exist_ok=True)
        shutil.copy2(temp_zip_file_path, dest_zip_file_path)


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
