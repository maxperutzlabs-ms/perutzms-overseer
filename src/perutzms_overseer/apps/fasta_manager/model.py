import logging
import pathlib
import re

import profasta

from perutzms_overseer.apps.fasta_manager.settings import FastaManagerSettings
from perutzms_overseer.domain.files import write_and_replace
from perutzms_overseer.domain.github import download_github_file

logger = logging.getLogger(__name__)
DECOY_TAG = "rev_"
_MAX_REPORTED_CONFLICTS = 5


class FastaManagerModel:
    destination_directory: pathlib.Path | None
    root_directory_fasta_subdir: str
    regex_pattern: str
    fasta_files_in_destination: list[pathlib.Path]
    fasta_files_with_decoys: set[pathlib.Path]
    fasta_repository_path: pathlib.Path | None
    contaminants_url: str | None
    settings: FastaManagerSettings

    def __init__(self):
        self.destination_directory = None
        self.root_directory_fasta_subdir = ""
        self.fasta_files_in_destination = []
        self.fasta_files_with_decoys = set()
        self.fasta_repository_path = None
        self.contaminants_url = None
        self.settings = FastaManagerSettings()
        self.regex_pattern = self.settings.regex_pattern

    def apply_settings(self, data: dict) -> None:
        self.settings.update_from_dict(data)
        self.regex_pattern = self.settings.regex_pattern
        self.root_directory_fasta_subdir = self.settings.fasta_subdirectory
        self.contaminants_url = self.settings.contaminants_github_url

    def set_destination_directory(self, path: pathlib.Path) -> None:
        """Set the destination and forget the FASTA files of the previous one."""
        self.destination_directory = path
        self.fasta_files_in_destination = []
        self.fasta_files_with_decoys = set()

    def update_fasta_files_in_destination(self):
        if self.destination_directory is None:
            return
        pattern = re.compile(self.regex_pattern)

        _fasta_files_in_destination = []
        _fasta_files_with_decoys = set()
        for file in self.destination_directory.glob("*"):
            if file.is_file() and pattern.match(file.name):
                if _validate_and_find_decoys(file):
                    _fasta_files_with_decoys.add(file)
                _fasta_files_in_destination.append(file)
        self.fasta_files_in_destination = _fasta_files_in_destination
        self.fasta_files_with_decoys = _fasta_files_with_decoys

    def contaminants_exist_in_destination(self) -> bool:
        if self.contaminants_url is None or self.destination_directory is None:
            return False
        contaminants_filename = self.contaminants_url.split("/")[-1]
        _files_in_destination = {
            path.name for path in self.destination_directory.glob("*")
        }
        return contaminants_filename in _files_in_destination

    def download_contaminants_from_github(self):
        if self.contaminants_url is None or self.destination_directory is None:
            return
        contaminants_filename = self.contaminants_url.split("/")[-1]
        save_contaminants_as = self.destination_directory / contaminants_filename
        download_github_file(self.contaminants_url, save_contaminants_as)

    def combine_fasta(
        self, selected_files: list[str], fasta_filename: str, add_decoy: bool
    ) -> int:
        """Combine selected FASTA files and return the number of dropped duplicates."""
        if self.destination_directory is None:
            raise ValueError("No destination directory is set.")

        files_for_combining = [
            filepath
            for filepath in self.fasta_files_in_destination
            if filepath.name in selected_files
        ]
        if not files_for_combining:
            raise ValueError("Tick at least one FASTA file to combine.")
        save_file_to = self.destination_directory / fasta_filename
        return _write_combined_fasta_file(
            files_for_combining, save_file_to, add_decoy=add_decoy
        )


def _write_combined_fasta_file(
    fasta_paths: list[pathlib.Path], output_path: pathlib.Path, add_decoy: bool
) -> int:
    """Combine multiple FASTA files into a single file and write to disk.

    Identical duplicate entries (same identifier, header and sequence) are kept once.
    Conflicting duplicates and files without entries raise ValueError before anything
    is written. An existing output file is replaced and can also be one of the input
    files.

    Args:
        fasta_paths: List of FASTA file paths.
        output_path: Path to the output file.
        add_decoy: If True, add decoy sequences to the output file.

    Returns:
        The number of identical duplicate entries that were dropped.
    """
    database, dropped_duplicates = _build_combined_database(
        fasta_paths, add_decoy=add_decoy
    )

    try:
        with write_and_replace(output_path) as temporary_path:
            database.write_fasta(temporary_path, header_writer="default")
            if add_decoy:
                profasta.decoy.write_decoy_fasta(
                    database,
                    temporary_path,
                    append=True,
                    keep_nterm_methionine=True,
                    decoy_tag=DECOY_TAG,
                )
    except OSError as error:
        reason = error.strerror or str(error)
        raise OSError(
            f"Could not save {output_path.name!r}: {reason}. "
            "Close the file if it is open in another program and try again."
        ) from error
    return dropped_duplicates


def _build_combined_database(
    fasta_paths: list[pathlib.Path], add_decoy: bool
) -> tuple[profasta.ProteinDatabase, int]:
    """Read FASTA files into one database, refusing empty files, decoys, conflicts."""
    header_parser = profasta.parser.get_parser("default")
    database = profasta.ProteinDatabase()
    sources: dict[str, str] = {}
    conflicts: list[str] = []
    empty_files: list[str] = []
    decoy_files: list[str] = []
    dropped_duplicates = 0

    for fasta_path in fasta_paths:
        file_has_decoys = False
        try:
            records = list(profasta.io.parse_fasta(fasta_path))
        except OSError as error:
            reason = error.strerror or str(error)
            raise OSError(
                f"Cannot read FASTA file {fasta_path.name!r}: {reason}"
            ) from error
        if not records:
            empty_files.append(fasta_path.name)

        for record_index, record in enumerate(records, start=1):
            try:
                parsed = header_parser.parse(record.header)
            except ValueError as error:
                raise ValueError(
                    f"FASTA header of entry {record_index} in {fasta_path.name!r} "
                    f"could not be parsed: {record.header!r}. {error}"
                ) from error

            if add_decoy and parsed.identifier.startswith(DECOY_TAG):
                file_has_decoys = True

            if parsed.identifier in database:
                existing = database[parsed.identifier]
                same_header = existing.header == parsed.header
                same_sequence = existing.sequence == record.sequence
                if same_header and same_sequence:
                    dropped_duplicates += 1
                    continue

                if not same_header and not same_sequence:
                    difference = "different header and sequence"
                elif not same_header:
                    difference = "different header"
                else:
                    difference = "different sequence"

                first_file = sources[parsed.identifier]
                location = (
                    f"within {fasta_path.name!r}"
                    if first_file == fasta_path.name
                    else f"in {first_file!r} and {fasta_path.name!r}"
                )
                conflicts.append(f"- {parsed.identifier} ({difference}, {location})")
            else:
                database.add_entry(
                    profasta.DatabaseEntry(
                        parsed.identifier,
                        parsed.header,
                        record.sequence,
                        parsed.header_fields,
                    )
                )
                sources[parsed.identifier] = fasta_path.name

        if file_has_decoys:
            decoy_files.append(fasta_path.name)

    if empty_files:
        names = ", ".join(repr(name) for name in empty_files)
        raise ValueError(
            f"These files contain no protein entries: {names}. A download or copy may "
            "have failed. Untick them or replace them with complete files."
        )

    if decoy_files:
        names = ", ".join(repr(name) for name in decoy_files)
        raise ValueError(
            f"Cannot add decoys because these files already contain decoy entries "
            f"starting with {DECOY_TAG!r}: {names}. "
            "Untick them or combine without adding decoys."
        )

    if conflicts:
        shown = conflicts[:_MAX_REPORTED_CONFLICTS]
        remaining = len(conflicts) - len(shown)
        if remaining:
            shown.append(f"... and {remaining} more.")
        raise ValueError(
            "The same identifier has different entries in the selected files:\n"
            + "\n".join(shown)
            + "\nUntick one of the files or correct the entries."
        )

    return database, dropped_duplicates


def _validate_and_find_decoys(path: pathlib.Path) -> bool:
    """Log warnings for issues in a FASTA file and check if it contains decoys.

    Returns:
        True if the file contains decoy entries. False if it contains none or cannot be
        read.
    """
    try:
        records = list(profasta.io.parse_fasta(path))
    except ValueError as error:
        logger.warning("%s", error)
        return False
    except OSError as error:
        logger.warning("Cannot read FASTA file '%s': %s", path, error)
        return False

    header_issues = profasta.validation.find_header_ascii_issues(records)
    if header_issues:
        non_ascii_chars = sorted(
            {char for issue in header_issues for char in issue.non_ascii_characters}
        )
        logger.warning(
            "Non-ASCII characters %r found in FASTA headers of file '%s'",
            non_ascii_chars,
            path,
        )

    sequence_issues = profasta.validation.find_sequence_issues(records)
    if sequence_issues:
        empty_count = sum(1 for issue in sequence_issues if issue.is_empty)
        invalid_chars = sorted(
            {char for issue in sequence_issues for char in issue.invalid_characters}
        )
        if empty_count:
            logger.warning(
                "%d empty sequence(s) found in FASTA file '%s'", empty_count, path
            )
        if invalid_chars:
            logger.warning(
                "Invalid sequence characters %r found in FASTA file '%s'",
                invalid_chars,
                path,
            )
    return any(record.header.lstrip().startswith(DECOY_TAG) for record in records)
