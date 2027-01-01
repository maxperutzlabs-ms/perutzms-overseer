from __future__ import annotations

import datetime
import logging
import pathlib
import re
from dataclasses import dataclass
from enum import Enum

import pandas as pd

from perutzms_overseer.apps.rawfile_analyzer.settings import RawfileAnalyzerSettings
from perutzms_overseer.domain.files import write_and_replace

logger = logging.getLogger(__name__)


@dataclass
class MetadataTableResult:
    """The result of reading metadata from raw files.

    Attributes:
        table: Metadata table for the readable raw files.
        skipped: Reason for each file or folder that could not be read, by name.
    """

    table: pd.DataFrame
    skipped: dict[str, str]

    def summarize_skipped(self) -> str:
        """Return a message listing the skipped files and why."""
        lines = [f"{name}: {reason}" for name, reason in self.skipped.items()]
        return "\n".join(["Skipped:", *lines])


class RawfileType(Enum):
    UNKONWN = 0
    THERMO_RAW = 1
    BRUKER_D = 2


class RawfileAnalyzerModel:
    raw_directory: pathlib.Path | None
    raw_files: list[pathlib.Path]
    raw_file_pattern: str
    root_directory_rawfile_subdir: str
    metadata_table_name: str
    regex_percentage_pattern: str
    settings: RawfileAnalyzerSettings

    def __init__(self):
        self.raw_directory = None
        self.raw_files = []
        self.raw_file_pattern = r"(?i)^.*\.(raw|d)$"  # TODO: Move to presenter / config
        self.settings = RawfileAnalyzerSettings()
        self.root_directory_rawfile_subdir = ""
        self.metadata_table_name = "metadata_table.tsv"
        self.regex_percentage_pattern = self.settings.regex_percentage_pattern

    def apply_settings(self, data: dict) -> None:
        self.settings.update_from_dict(data)
        self.root_directory_rawfile_subdir = self.settings.rawfile_subdirectory
        self.metadata_table_name = self.settings.metadata_table_name
        self.regex_percentage_pattern = self.settings.regex_percentage_pattern

    def scan_directory(self):
        """Scan directory for .raw files and return paths."""
        if not self.raw_directory:
            return []

        raw_files = []
        for file in self.raw_directory.iterdir():
            if re.match(self.raw_file_pattern, file.name):
                raw_files.append(file)
        self.raw_files = raw_files

    @property
    def metadata_table_path(self) -> pathlib.Path | None:
        """Return the metadata table path, or None if no folder is set."""
        if self.raw_directory is None:
            return None
        return self.raw_directory / self.metadata_table_name

    def build_metadata_table(self) -> MetadataTableResult:
        """Read metadata for the scanned raw files."""
        return create_metadata_table(self.raw_files, self.regex_percentage_pattern)

    def write_metadata_table(self, table: pd.DataFrame) -> pathlib.Path:
        """Write the metadata table atomically to the configured TSV file."""
        output_path = self.metadata_table_path
        if output_path is None:
            raise ValueError("No rawfile directory is set.")
        try:
            with write_and_replace(output_path) as temporary_path:
                table.to_csv(temporary_path, sep="\t", index=False)
        except PermissionError as error:
            raise PermissionError(
                f"Could not write {output_path.name!r}. Close the file if it is open"
                " in another program (for example Excel) and try again. Otherwise,"
                " check that you may write to this folder."
            ) from error
        except OSError as error:
            raise OSError(
                f"Could not write {output_path.name!r}: {error.strerror or error}."
            ) from error
        return output_path


def create_metadata_table(
    rawfiles: list[pathlib.Path], regex_percentage_pattern: str
) -> MetadataTableResult:
    """Generate raw file metadata table, skipping files that cannot be read.

    Args:
        rawfiles: List of rawfiles.
        regex_percentage_pattern: Regex pattern to extract injection percentage.

    Returns:
        The metadata table for readable files and a mapping of skipped file names
        to the reason they were skipped.

    Raises:
        ValueError: If the regex pattern captures text that is not a number.
    """
    all_metadata = []
    skipped: dict[str, str] = {}
    for rawfile in rawfiles:
        try:
            metadata = extract_rawfile_metadata(rawfile, regex_percentage_pattern)
        except OSError as error:
            reason = error.strerror or str(error)
        except NotImplementedError as error:
            reason = str(error)
        else:
            all_metadata.append(metadata)
            continue
        skipped[rawfile.name] = reason
        logger.warning("Raw file skipped: %s (%s)", rawfile, reason)

    if not all_metadata:
        return MetadataTableResult(table=pd.DataFrame(), skipped=skipped)

    metadata_table = pd.DataFrame(all_metadata)
    metadata_table = metadata_table.sort_values(by=["Acquisition time"])

    extracted_run_numbers = [
        _extract_run_number(filename) for filename in metadata_table["Filename"]
    ]
    run_numbers = [number for number in extracted_run_numbers if number is not None]
    # Do not mix numbers from file names with positions by acquisition time
    if len(run_numbers) == len(extracted_run_numbers):
        metadata_table["Run number"] = run_numbers
        # Sort again, as timsHT run numbers might be more reliable than acquisition time
        metadata_table = metadata_table.sort_values(
            by=["Run number", "Acquisition time"]
        )
    else:
        metadata_table["Run number"] = range(1, len(metadata_table) + 1)

    return MetadataTableResult(table=metadata_table, skipped=skipped)


def extract_rawfile_metadata(
    rawfile: pathlib.Path, regex_percentage_pattern: str
) -> dict[str, str | float | None]:
    """Extract metadata from a rawfile.

    Args:
        rawfile: Path to rawfile.
        regex_percentage_pattern: Regex pattern to extract injection percentage.

    Returns:
        Dictionary with metadata.
    """
    rawfile_type = _get_rawfile_type(rawfile)
    if rawfile_type == RawfileType.UNKONWN:
        suffix = rawfile.suffix.lower()
        if suffix == ".raw" and rawfile.is_dir():
            raise NotImplementedError("is a folder, but a Thermo '.raw' must be a file")
        if suffix == ".d" and rawfile.is_file():
            raise NotImplementedError("is a file, but a Bruker '.d' must be a folder")
        raise NotImplementedError("is not a supported raw file")
    injection_percentage = _extract_injection_percentage(
        rawfile.name, regex_percentage_pattern
    )

    if rawfile_type == RawfileType.THERMO_RAW:
        creation_datetime = _get_file_creation_time(rawfile)
    elif rawfile_type == RawfileType.BRUKER_D:
        creation_datetime = _get_bruker_dfile_creation_time(rawfile)
    else:
        raise NotImplementedError(
            f"Time exraction for rawfile type {rawfile_type} is not supported."
        )

    if rawfile.is_file():
        file_size = rawfile.stat().st_size
    else:
        file_size = 0
        for dirpath, _, filenames in rawfile.walk(on_error=_reraise_walk_error):
            for filename in filenames:
                file_size += (dirpath / filename).stat().st_size
    file_size_mb = round(file_size / 1024 / 1024, 2)

    metadata = {
        "Filename": rawfile.name,
        "Sample amount injected [%]": injection_percentage,
        "Acquisition time": creation_datetime,
        "File size [MB]": file_size_mb,
    }
    return metadata


def _get_file_creation_time(filepath: pathlib.Path) -> str:
    """Get creation time of file.

    Uses the earlier of creation and modification time. Where the file system
    reports no creation time (e.g. on Linux), uses the modification time.
    """
    stat = filepath.stat()
    birth_time = getattr(stat, "st_birthtime", None)
    creation_time = (
        stat.st_mtime if birth_time is None else min(birth_time, stat.st_mtime)
    )
    return datetime.datetime.fromtimestamp(creation_time).strftime("%Y-%m-%d %H:%M:%S")


def _reraise_walk_error(error: OSError) -> None:
    raise error


def _get_bruker_dfile_creation_time(rawfile: pathlib.Path) -> str:
    # iterdir raises PermissionError, whereas glob ignores it
    tdf_file = next(
        (entry for entry in rawfile.iterdir() if entry.suffix.lower() == ".tdf"),
        None,
    )
    if tdf_file is None:
        raise FileNotFoundError("contains no '.tdf' file")
    return _get_file_creation_time(tdf_file)


def _extract_injection_percentage(filename: str, pattern: str) -> float | None:
    """Return the percentage in a file name, or None if the pattern captures nothing."""
    # An optional group can match without capturing text before the actual percentage
    captured = (match.group(1) for match in re.finditer(pattern, filename))
    percentage_string = next((text for text in captured if text), None)
    if percentage_string is None:
        return None
    try:
        # float() ignores underscores between digits, so '20260101_50' would be valid
        return float(percentage_string.replace("c", ".").replace("_", " "))
    except ValueError as error:
        raise ValueError(
            "The setting 'regex_percentage_pattern' of the Rawfile Analyzer does not"
            f" fit the file names. In {filename!r}, the pattern '{pattern}' finds"
            f" {percentage_string!r}, but this is not a number. Correct the setting so"
            " that the parentheses contain only the number, and restart the app."
        ) from error


def _extract_run_number(filename: str) -> int | None:
    if "timsHT" not in filename:
        return None
    last_part = pathlib.Path(filename).stem.split("_")[-1]
    if last_part.isdecimal():
        return int(last_part)
    return None


def _get_rawfile_type(rawfile: pathlib.Path) -> RawfileType:
    """Get rawfile type."""
    if rawfile.suffix.lower() == ".raw" and rawfile.is_file():
        return RawfileType.THERMO_RAW
    elif rawfile.suffix.lower() == ".d" and rawfile.is_dir():
        return RawfileType.BRUKER_D
    else:
        return RawfileType.UNKONWN
