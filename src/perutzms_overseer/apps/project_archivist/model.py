import datetime
import logging
import os
import pathlib
import re
import shutil
import stat
import time
import warnings
import zipfile
import zlib
from collections.abc import Callable
from dataclasses import dataclass
from typing import IO, cast

import nbconvert.exporters
import nbformat

from perutzms_overseer import __version__
from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings

logger = logging.getLogger(__name__)

# Called with the current stage, the amount done and the total amount of this stage
type ProgressCallback = Callable[[str, int, int], None]

_SUMMARY_NAME = "archive_summary.txt"
_CHUNK_SIZE = 4 * 1024 * 1024
_RENAME_ATTEMPTS = 5
_RENAME_PAUSE_SECONDS = 2.0


class ArchiveCancelledError(Exception):
    """Raised by a project scan or by `create_archive()` when the user cancels it."""

    def __init__(self) -> None:
        super().__init__("The archiving was cancelled.")


@dataclass(frozen=True)
class ProjectFile:
    """A file in the project folder, with its size in bytes during the scan."""

    path: pathlib.Path
    size: int


@dataclass(frozen=True)
class ArchivePlan:
    """Result of a project scan: what an archive will contain and where it goes.

    Attributes:
        project_path: Folder of the project.
        target_folder: Folder of the finished archive.
        files_to_copy: Files that are copied one by one.
        files_to_zip: Files that are added to the zip file.
        skipped_files: Files that the archive rules leave out.
        skipped_folders: Folders that are left out with everything in them, because of
            the archive rules or because they are links to another folder. Their content
            is not scanned.
    """

    project_path: pathlib.Path
    target_folder: pathlib.Path
    files_to_copy: list[ProjectFile]
    files_to_zip: list[ProjectFile]
    skipped_files: list[ProjectFile]
    skipped_folders: list[pathlib.Path]

    @property
    def incomplete_folder(self) -> pathlib.Path:
        """Folder that holds the archive until it is finished and checked."""
        return _get_incomplete_folder(self.target_folder)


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
                This includes the folder of the unfinished archive.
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
        unused_folder = _find_unused_folder(target_folder)
        # An unfinished archive can be deleted, which must never delete the project
        incomplete_folder = _get_incomplete_folder(unused_folder)
        if project_path.is_relative_to(incomplete_folder.resolve()):
            raise ValueError(
                f"The project {self.project_path} is inside the folder"
                f" {incomplete_folder}, which is needed for the unfinished archive."
                " Select another destination."
            )
        return unused_folder

    def scan_project(
        self, is_cancelled: Callable[[], bool] = lambda: False
    ) -> ArchivePlan:
        """Determine what an archive of the project will contain, without writing.

        Args:
            is_cancelled: Function that returns True if the scan must stop. It is
                called for each file and folder.

        Raises:
            ArchiveCancelledError: If `is_cancelled` returned True.
            ValueError: If `determine_target_folder()` refuses the selected folders.
            OSError: If a folder is missing, or if a file or folder cannot be read.
        """
        target_folder = self.determine_target_folder()
        # Set, because determine_target_folder raises an error otherwise
        assert self.project_path is not None

        files, skipped_files, skipped_folders = _select_files_from_project(
            self.project_path, self.exclusion_patterns_archive, is_cancelled
        )
        paths_to_zip = set(
            _select_files_for_zipping(
                [file.path for file in files],
                self.project_path,
                self.inclusion_folders_zip,
                self.exclusion_patterns_zip,
            )
        )
        return ArchivePlan(
            project_path=self.project_path,
            target_folder=target_folder,
            files_to_copy=[file for file in files if file.path not in paths_to_zip],
            files_to_zip=[file for file in files if file.path in paths_to_zip],
            skipped_files=skipped_files,
            skipped_folders=skipped_folders,
        )


def create_archive(
    plan: ArchivePlan,
    report_progress: ProgressCallback = lambda stage, done, total: None,
    is_cancelled: Callable[[], bool] = lambda: False,
) -> pathlib.Path:
    """Create and check the archive that a project scan has planned.

    Everything is written into `plan.incomplete_folder`, which gets its final name as
    the last action. This folder stays on disk after an error or if the user cancels.
    The archiving stops at the first file that cannot be read. Only a notebook that
    cannot be converted to HTML does not stop it, because the archive contains the
    notebook itself.

    Args:
        plan: Result of `ProjectArchivistModel.scan_project()`.
        report_progress: Function that is called with the name of the current stage, the
            amount done and the total amount of this stage. It is called for each file
            and for each chunk of a large file.
        is_cancelled: Function that returns True if the archiving must stop. It is
            checked as often as the progress is reported.

    Returns:
        The folder that contains the finished archive.

    Raises:
        ArchiveCancelledError: If `is_cancelled` returned True.
        FileExistsError: If the archive or an unfinished archive with the same name
            exists already.
        OSError: If a file cannot be read or written, if the check finds a missing or
            damaged file, or if the finished archive cannot be renamed.
    """
    folder = plan.incomplete_folder
    for existing_folder in (plan.target_folder, folder):
        if existing_folder.exists():
            raise FileExistsError(
                f"The folder {existing_folder} exists already. Rename or delete it, and"
                " archive the project again."
            )
    if is_cancelled():
        raise ArchiveCancelledError
    progress = _Progress(report_progress, is_cancelled)

    logger.info("Copying %d files to %s", len(plan.files_to_copy), folder)
    folder.mkdir()
    copied_sizes = _copy_files(plan, progress)

    notebook_paths = _select_notebook_files(
        [file.path for file in plan.files_to_copy + plan.files_to_zip]
    )
    logger.info("Converting %d notebooks to HTML", len(notebook_paths))
    html_sizes, failed_notebooks = _convert_notebooks(plan, notebook_paths, progress)

    logger.info("Zipping %d files", len(plan.files_to_zip))
    # A restored project can contain the zip file and the summary of its old archive
    zip_path = _find_unused_file(folder / f"{plan.target_folder.name}.zip")
    zipped_sizes = _zip_files(plan, zip_path, progress)

    logger.info("Checking the archive")
    _check_written_files(copied_sizes | html_sizes, progress)
    _check_zip(zip_path, zipped_sizes, progress)

    summary = _create_summary(plan, copied_sizes, zipped_sizes, failed_notebooks)
    summary_path = _find_unused_file(folder / _SUMMARY_NAME)
    summary_path.write_text(summary, encoding="utf-8")
    _rename_finished_archive(folder, plan.target_folder)
    return plan.target_folder


def has_incomplete_folder(plan: ArchivePlan) -> bool:
    """Check if an earlier archiving has left `plan.incomplete_folder`.

    A link to another folder does not count, because the app never creates one and
    must not delete anything in the other folder.
    """
    folder = plan.incomplete_folder
    return folder.is_dir() and not (folder.is_symlink() or folder.is_junction())


def is_incomplete_folder_finished(plan: ArchivePlan) -> bool:
    """Check if `plan.incomplete_folder` is a complete archive that was not renamed.

    The summary is written after the check of the archive, so its presence means that
    only the last action, the renaming, is missing.
    """
    return _get_expected_summary_path(plan).exists()


def delete_incomplete_folder(plan: ArchivePlan) -> None:
    """Delete `plan.incomplete_folder`, which an earlier archiving has left.

    Call this only if `has_incomplete_folder()` returns True and the user agrees.

    Raises:
        OSError: If a file or folder cannot be deleted.
    """
    # First, so that a partly deleted folder is not mistaken for a complete archive
    summary_path = _get_expected_summary_path(plan)
    try:
        summary_path.unlink(missing_ok=True)
    except PermissionError as error:
        _make_writable_and_retry(os.unlink, str(summary_path), error)
    shutil.rmtree(plan.incomplete_folder, onexc=_make_writable_and_retry)


def describe_skipped_content(plan: ArchivePlan) -> list[str]:
    """List the skipped files and folders of a project as lines of text."""
    return [
        *_create_section(
            "Skipped files",
            [
                f"{_get_relative_name(plan, file.path)} ({format_size(file.size)})"
                for file in plan.skipped_files
            ],
        ),
        "",
        *_create_section(
            "Skipped folders, with everything in them",
            [_get_relative_name(plan, path) for path in plan.skipped_folders],
        ),
    ]


def format_size(size: int) -> str:
    """Format a number of bytes with the units that the Windows Explorer uses."""
    if size < 1024:
        return f"{size} bytes"
    value = size / 1024
    for unit in ("KB", "MB", "GB"):
        if value < 1024:
            return f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


class _Progress:
    """Progress of the current stage, which also stops the archiving on request."""

    def __init__(self, report: ProgressCallback, is_cancelled: Callable[[], bool]):
        self._report = report
        self._is_cancelled = is_cancelled
        self._stage = ""
        self._done = 0
        self._total = 0

    def start(self, stage: str, total: int) -> None:
        self._stage, self._done, self._total = stage, 0, total
        self.advance(0)

    def advance(self, amount: int) -> None:
        if self._is_cancelled():
            raise ArchiveCancelledError
        # A file can have grown since the scan
        self._done = min(self._done + amount, self._total)
        self._report(self._stage, self._done, self._total)


def _get_incomplete_folder(target_folder: pathlib.Path) -> pathlib.Path:
    return target_folder.with_name(f"{target_folder.name}.incomplete")


def _get_expected_summary_path(plan: ArchivePlan) -> pathlib.Path:
    """Return the path that the summary has in a complete `plan.incomplete_folder`.

    A restored project contains the summary of its old archive. This one is copied, so
    the summary of the new archive has the first name that the project does not use.
    """
    name = _find_unused_file(plan.project_path / _SUMMARY_NAME).name
    return plan.incomplete_folder / name


def _make_writable_and_retry(
    function: Callable[[str], object], path: str, error: BaseException
) -> None:
    """Delete a read-only file or folder, which Windows refuses at first.

    Copies of read-only files are read-only too.
    """
    if function not in (os.unlink, os.rmdir):
        raise error
    os.chmod(path, stat.S_IWRITE)
    function(path)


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


def _find_unused_file(path: pathlib.Path) -> pathlib.Path:
    """Return the path, or the first numbered name next to it that does not exist."""
    candidate = path
    counter = 2
    while candidate.exists():
        candidate = path.with_name(f"{path.stem}_{counter}{path.suffix}")
        counter += 1
    return candidate


def _select_files_from_project(
    project_path: pathlib.Path,
    exclusion_patterns: list[str],
    is_cancelled: Callable[[], bool] = lambda: False,
) -> tuple[list[ProjectFile], list[ProjectFile], list[pathlib.Path]]:
    """Scan project files to determine which should be archived.

    Args:
        project_path: Root path of the project
        exclusion_patterns: List of regex patterns for files and folders to exclude from
            the archive. Note that the patterns are matched against the relative path of
            a file or folder within the project directory.
        is_cancelled: Function that returns True if the scan must stop.

    Returns:
        The files that should be included, the skipped files and the skipped folders

    Raises:
        ArchiveCancelledError: If `is_cancelled` returned True.
        OSError: If a file or folder cannot be read.
    """
    compiled_exclusion_patterns = [
        re.compile(pattern) for pattern in exclusion_patterns
    ]

    def should_exclude(file_path: pathlib.Path) -> bool:
        if is_cancelled():
            raise ArchiveCancelledError
        path_str = file_path.relative_to(project_path).as_posix()
        return any(pattern.search(path_str) for pattern in compiled_exclusion_patterns)

    def raise_error(error: OSError) -> None:
        raise error

    selected_files = []
    skipped_files = []
    skipped_folders = []
    # Without onerror, os.walk leaves out folders that it cannot read
    for root, dirs, files in os.walk(project_path, topdown=True, onerror=raise_error):
        current_directory = pathlib.Path(root)
        entered_folders = []
        for folder_name in dirs:
            folder_path = current_directory / folder_name
            if should_exclude(folder_path):
                skipped_folders.append(folder_path)
            elif folder_path.is_symlink() or folder_path.is_junction():
                logger.warning("Skipping %s, a link to another folder", folder_path)
                skipped_folders.append(folder_path)
            else:
                entered_folders.append(folder_name)
        dirs[:] = entered_folders

        for file_name in files:
            file_path = current_directory / file_name
            if should_exclude(file_path):
                # lstat, because a broken link must not stop the scan if it is skipped
                skipped_files.append(ProjectFile(file_path, file_path.lstat().st_size))
            else:
                selected_files.append(ProjectFile(file_path, file_path.stat().st_size))

    return selected_files, skipped_files, skipped_folders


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


def _copy_files(plan: ArchivePlan, progress: _Progress) -> dict[pathlib.Path, int]:
    """Copy files into the unfinished archive, and return the size of each copy."""
    progress.start("Copying files", sum(file.size for file in plan.files_to_copy))
    sizes = {}
    for file in plan.files_to_copy:
        copy_path = plan.incomplete_folder / file.path.relative_to(plan.project_path)
        copy_path.parent.mkdir(parents=True, exist_ok=True)
        with open(copy_path, "wb") as copy:
            sizes[copy_path] = _copy_content(file.path, copy, progress)
        shutil.copystat(file.path, copy_path)
    return sizes


def _zip_files(
    plan: ArchivePlan, zip_path: pathlib.Path, progress: _Progress
) -> dict[str, int]:
    """Create the zip file, and return the name and the size of each file in it."""
    progress.start("Zipping files", sum(file.size for file in plan.files_to_zip))
    sizes = {}
    with zipfile.ZipFile(zip_path, "w") as archive:
        for file in plan.files_to_zip:
            name = file.path.relative_to(plan.project_path).as_posix()
            # Zip files cannot store dates before 1980, which strict_timestamps rejects
            info = zipfile.ZipInfo.from_file(file.path, name, strict_timestamps=False)
            info.compress_type = zipfile.ZIP_DEFLATED
            # Files over 2 GB need zip64
            with archive.open(info, "w", force_zip64=True) as entry:
                sizes[name] = _copy_content(file.path, entry, progress)
    return sizes


def _copy_content(
    source_path: pathlib.Path, destination: IO[bytes], progress: _Progress
) -> int:
    """Copy the content of a file in chunks, and return the number of bytes."""
    size = 0
    with open(source_path, "rb") as source:
        while True:
            try:
                chunk = source.read(_CHUNK_SIZE)
            except OSError as error:
                # Unlike errors of open(), these do not name the file
                raise OSError(f"Cannot read {source_path}: {error}") from error
            if not chunk:
                break
            try:
                destination.write(chunk)
            except OSError as error:
                raise OSError(
                    f"Cannot write {source_path} to the archive: {error}"
                ) from error
            size += len(chunk)
            progress.advance(len(chunk))
        if size != os.fstat(source.fileno()).st_size:
            raise OSError(
                f"The file {source_path} changed while it was archived. Close the"
                " program that uses it, and archive the project again."
            )
    return size


def _convert_notebooks(
    plan: ArchivePlan, notebook_paths: list[pathlib.Path], progress: _Progress
) -> tuple[dict[pathlib.Path, int], list[pathlib.Path]]:
    """Write an HTML version of each notebook into the unfinished archive.

    The modification time of the notebook is added to the name of the HTML file.

    Returns:
        The size of each HTML file, and the notebooks that could not be converted
    """
    progress.start("Converting notebooks", len(notebook_paths))
    sizes = {}
    failed_notebooks = []
    for notebook_path in notebook_paths:
        content = notebook_path.read_bytes()
        try:
            html = _convert_notebook_to_html(content)
        except Exception as error:
            logger.warning(
                "Could not convert %s to HTML, the archive contains only the notebook"
                " itself: %s",
                notebook_path,
                error,
            )
            failed_notebooks.append(notebook_path)
        else:
            timestamp = datetime.datetime.fromtimestamp(notebook_path.stat().st_mtime)
            html_name = f"{notebook_path.stem}_{timestamp:%Y%m%d-%H%M%S}.html"
            relative_folder = notebook_path.parent.relative_to(plan.project_path)
            html_folder = plan.incomplete_folder / relative_folder
            html_folder.mkdir(parents=True, exist_ok=True)
            html_path = _find_unused_file(html_folder / html_name)
            sizes[html_path] = html_path.write_bytes(html)
        progress.advance(1)
    return sizes, failed_notebooks


def _convert_notebook_to_html(content: bytes) -> bytes:
    """Convert the content of a Jupyter notebook file to that of an HTML file."""
    notebook = cast(
        nbformat.NotebookNode, nbformat.reads(content.decode("utf-8"), as_version=4)
    )
    html_exporter = nbconvert.exporters.HTMLExporter()
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", UserWarning)
        html_output, _ = html_exporter.from_notebook_node(notebook)
    return html_output.encode("utf-8")


def _check_written_files(
    expected_sizes: dict[pathlib.Path, int], progress: _Progress
) -> None:
    """Raise an error if a file in the archive is missing or has the wrong size."""
    progress.start("Checking copied files", len(expected_sizes))
    for path, expected_size in expected_sizes.items():
        size = path.stat().st_size
        if size != expected_size:
            raise OSError(
                f"The file {path} in the archive is incomplete: it has {size} instead"
                f" of {expected_size} bytes. Archive the project again."
            )
        progress.advance(1)


def _check_zip(
    zip_path: pathlib.Path, expected_sizes: dict[str, int], progress: _Progress
) -> None:
    """Raise an error if a file in the zip is missing or damaged.

    Like `ZipFile.testzip()`, this reads the whole zip and compares the checksums, but
    it reports the progress and can be cancelled.
    """
    progress.start("Checking the zip file", sum(expected_sizes.values()))
    damaged_message = f"The zip file {zip_path} is damaged. Archive the project again."
    try:
        with zipfile.ZipFile(zip_path) as archive:
            sizes = {info.filename: info.file_size for info in archive.infolist()}
            if sizes != expected_sizes:
                raise OSError(damaged_message)
            for name in sizes:
                with archive.open(name) as entry:
                    while chunk := entry.read(_CHUNK_SIZE):
                        progress.advance(len(chunk))
    except (zipfile.BadZipFile, zlib.error, EOFError) as error:
        raise OSError(f"{damaged_message} ({error})") from error


def _create_summary(
    plan: ArchivePlan,
    copied_sizes: dict[pathlib.Path, int],
    zipped_sizes: dict[str, int],
    failed_notebooks: list[pathlib.Path],
) -> str:
    """Create the text of the summary file."""
    lines = [
        f"Project: {plan.project_path}",
        f"Archived: {datetime.datetime.now():%Y-%m-%d %H:%M}",
        f"Created with: PerutzMS Overseer {__version__}",
        "",
        f"Copied files: {len(copied_sizes)}"
        f" ({format_size(sum(copied_sizes.values()))})",
        f"Files in the zip: {len(zipped_sizes)}"
        f" ({format_size(sum(zipped_sizes.values()))} before compression)",
        "",
        *describe_skipped_content(plan),
        "",
        *_create_section(
            "Notebooks that could not be converted to HTML",
            [_get_relative_name(plan, path) for path in failed_notebooks],
        ),
    ]
    return "\n".join(lines) + "\n"


def _create_section(title: str, lines: list[str]) -> list[str]:
    return [f"{title}: {len(lines)}", *(f"  {line}" for line in lines)]


def _get_relative_name(plan: ArchivePlan, path: pathlib.Path) -> str:
    return path.relative_to(plan.project_path).as_posix()


def _rename_finished_archive(folder: pathlib.Path, target_folder: pathlib.Path) -> None:
    """Give the finished archive its final name.

    Windows refuses this while a file in the folder is open, for example during a virus
    scan, so it is tried several times.
    """
    for attempt in range(1, _RENAME_ATTEMPTS + 1):
        try:
            folder.rename(target_folder)
            return
        except FileExistsError as error:
            raise FileExistsError(
                f"The archive is complete, but the folder {target_folder} was created"
                f" by someone else meanwhile. Rename {folder} to an unused name"
                " yourself."
            ) from error
        except OSError as error:
            if attempt == _RENAME_ATTEMPTS:
                raise OSError(
                    f"The archive is complete, but the folder {folder} could not be"
                    f" renamed. Close all programs that use files in it, and rename it"
                    f" to {target_folder.name} yourself. ({error})"
                ) from error
            time.sleep(_RENAME_PAUSE_SECONDS)
