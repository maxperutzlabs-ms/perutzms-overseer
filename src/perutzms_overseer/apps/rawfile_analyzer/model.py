import datetime
import pathlib
import re
from enum import Enum

import pandas as pd

from perutzms_overseer.apps.rawfile_analyzer.settings import RawfileAnalyzerSettings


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

    def export_metadata(self):
        """Save rawfile metadata to tsv file."""
        if self.raw_directory is None:
            return
        output_path = self.raw_directory / self.metadata_table_name
        metadata_table = create_metadata_table(
            self.raw_files, self.regex_percentage_pattern
        )
        metadata_table.to_csv(output_path, sep="\t", index=False)


def create_metadata_table(
    rawfiles: list[pathlib.Path], regex_percentage_pattern: str
) -> pd.DataFrame:
    """Generate raw file metadata table.

    Args:
        rawfiles: List of rawfiles.
        regex_percentage_pattern: Regex pattern to extract injection percentage.
    """
    all_metadata = []
    for rawfile in rawfiles:
        metadata = extract_rawfile_metadata(rawfile, regex_percentage_pattern)
        all_metadata.append(metadata)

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

    return metadata_table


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
        raise NotImplementedError(
            f"Rawfile metadata extraction for '{rawfile.name}' is not implemented."
        )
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
        file_size = sum(f.stat().st_size for f in rawfile.rglob("*") if f.is_file())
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


def _get_bruker_dfile_creation_time(rawfile: pathlib.Path) -> str:
    # find the file ending with .tdf
    tdf_file = next(rawfile.glob("*.tdf"), None)
    if tdf_file is None:
        raise FileNotFoundError(
            f"No '.tdf' file found in the bruker '.d' folder {rawfile}."
        )
    return _get_file_creation_time(tdf_file)


def _extract_injection_percentage(filename: str, pattern: str) -> float | None:
    regex_match = re.search(pattern, filename)
    if regex_match:
        percentage_string = regex_match.group(1)
        percentage = float(percentage_string.replace("c", "."))
        return percentage
    return None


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
