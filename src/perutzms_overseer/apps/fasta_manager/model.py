import logging
import os
import pathlib
import re
import shutil

import profasta

from perutzms_overseer.apps.fasta_manager.settings import FastaManagerSettings
from perutzms_overseer.domain.github import download_github_file

logger = logging.getLogger(__name__)
DECOY_TAG = "rev_"


class FastaManagerModel:
    destination_directory: pathlib.Path | None
    root_directory_fasta_subdir: str
    regex_pattern: str
    fasta_files_in_destination: list[pathlib.Path]
    fasta_repository_path: pathlib.Path | None
    contaminants_url: str | None
    settings: FastaManagerSettings

    def __init__(self):
        self.destination_directory = None
        self.root_directory_fasta_subdir = ""
        self.fasta_files_in_destination = []
        self.fasta_repository_path = None
        self.contaminants_url = None
        self.settings = FastaManagerSettings()
        self.regex_pattern = self.settings.regex_pattern

    def apply_settings(self, data: dict) -> None:
        # The presenter applies the regex pattern, because it reports an invalid one
        self.settings.update_from_dict(data)
        self.root_directory_fasta_subdir = self.settings.fasta_subdirectory
        self.contaminants_url = self.settings.contaminants_github_url

    def set_regex_pattern(self, pattern: str) -> None:
        """Set the pattern that selects FASTA files by name.

        Raises:
            re.error: If `pattern` is not a valid regular expression. The previous
                pattern is kept.
        """
        re.compile(pattern)
        self.regex_pattern = pattern

    def set_destination_directory(self, path: pathlib.Path) -> None:
        """Set the destination and forget the FASTA files of the previous one."""
        self.destination_directory = path
        self.fasta_files_in_destination = []

    def update_fasta_files_in_destination(self):
        if self.destination_directory is None:
            return
        pattern = re.compile(self.regex_pattern)

        _fasta_files_in_destination = []
        for file in self.destination_directory.glob("*"):
            if file.is_file() and pattern.match(file.name):
                _validate_fasta_file(file)
                _fasta_files_in_destination.append(file)
        self.fasta_files_in_destination = _fasta_files_in_destination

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

    def copy_file_from_repository(self, file_path: pathlib.Path):
        """Copy a file from the repository to the destination directory.

        Raises:
            FileExistsError: If the file already exists in the destination directory.
        """
        if self.destination_directory is None:
            return
        copy_file_to = self.destination_directory / file_path.name
        if copy_file_to.exists():
            raise FileExistsError(f"File {copy_file_to} already exists in destination")
        shutil.copy2(file_path, copy_file_to)

    def combine_fasta(
        self, selected_files: list[str], fasta_filename: str, add_decoy: bool
    ):
        if self.destination_directory is None:
            return

        files_for_combining = []
        for filepath in self.fasta_files_in_destination:
            if filepath.name in selected_files:
                files_for_combining.append(filepath)

        if not files_for_combining:
            return
        save_file_to = self.destination_directory / fasta_filename
        _write_combined_fasta_file(
            files_for_combining, save_file_to, add_decoy=add_decoy
        )


def _write_combined_fasta_file(
    fasta_paths: list[pathlib.Path], output_path: pathlib.Path, add_decoy: bool
):
    """Combine multiple FASTA files into a single file and write to disk.s

    Args:
        fasta_paths: List of FASTA file paths
        output_path: Path to the output file
        add_decoy: If True, Add decoy sequences to the output file
    """
    protein_dbs = []
    for fasta_path in fasta_paths:
        db = profasta.ProteinDatabase.from_fasta(fasta_path, header_parser="default")
        protein_dbs.append(db)

    if os.path.exists(output_path):
        os.remove(output_path)

    for db in protein_dbs:
        db.write_fasta(output_path, header_writer="default", append=True)
    if add_decoy:
        for db in protein_dbs:
            profasta.decoy.write_decoy_fasta(
                db,
                output_path,
                append=True,
                keep_nterm_methionine=True,
                decoy_tag=DECOY_TAG,
            )


def _validate_fasta_file(path: pathlib.Path) -> None:
    """Validate headers and sequences of a FASTA file and log warnings for issues."""
    try:
        records = list(profasta.io.parse_fasta(path))
    except ValueError as error:
        logger.warning("%s", error)
        return
    except OSError as error:
        logger.warning("Cannot read FASTA file '%s': %s", path, error)
        return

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
