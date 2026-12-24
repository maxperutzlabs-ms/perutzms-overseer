from __future__ import annotations

import pathlib

import pytest

from perutzms_overseer.apps.project_archivist.model import (
    _select_files_for_zipping,
    _select_files_from_project,
)
from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings


def _is_archived_by_default(project_path: pathlib.Path, relative_path: str) -> bool:
    file_path = project_path / relative_path
    file_path.parent.mkdir(parents=True)
    file_path.write_bytes(b"x")
    exclusion_patterns = ProjectArchivistSettings().exclusion_patterns_archive
    return file_path in _select_files_from_project(project_path, exclusion_patterns)


@pytest.mark.unit
class TestSelectFilesFromProject:
    @pytest.mark.parametrize(
        "relative_path",
        [
            "data/raw/run1.raw",
            "data/raw/batch1/RUN1.RAW",
            "data/raw/run1.d/analysis.tdf",
            "data/raw/run1.d.zip",
            "data/raw/run1.mgf",
            "data/raw/run1.mzML",
            "data/raw/run1.mzBIN",
            "data/raw/run1.htrms",
            "data/processed/mq/p0/part.bin",
            "data/processed/mq/n0/part.bin",
            "data/fasta/human.fasta.fas",
            "data/fasta/human.fasta.fas.1.pepindex",
            ".venv/pyvenv.cfg",
            "notebooks/.venv/pyvenv.cfg",
            "notebooks/.ipynb_checkpoints/analysis-checkpoint.ipynb",
            "src/__pycache__/helpers.pyc",
            "src/.mypy_cache/cache.json",
        ],
    )
    def test_default_exclusions_skip_file(
        self, tmp_path: pathlib.Path, relative_path: str
    ):
        assert not _is_archived_by_default(tmp_path, relative_path)

    @pytest.mark.parametrize(
        "relative_path",
        [
            "data/raw/sample_list.docx",
            "data/raw/run.design.tsv",
            "data/raw/x.raw.tsv",
            "data/raw/run1.raw.gz",
            "data/raw/2026.december/notes.txt",
            "data/processed/mq/p01_table.txt",
            "data/processed/mq/p0123_x/table.txt",
            "data/processed/run1.mgf",
            "data/fasta/human.fasta",
            "data/fasta/human.fasta.fasta",
            "notebooks/myvenv/notes.txt",
            "src/__pycache__notes.txt",
        ],
    )
    def test_default_exclusions_keep_file(
        self, tmp_path: pathlib.Path, relative_path: str
    ):
        assert _is_archived_by_default(tmp_path, relative_path)


@pytest.mark.unit
class TestSelectFilesForZipping:
    def test_default_settings_select_files_in_data_except_sne(
        self, tmp_path: pathlib.Path
    ):
        settings = ProjectArchivistSettings()
        zipped = [tmp_path / "data" / "table.tsv", tmp_path / "data" / "run.sne.log"]
        not_zipped = [
            tmp_path / "data" / "run.sne",
            tmp_path / "database.xlsx",
            tmp_path / "data_old" / "table.tsv",
        ]

        selected = _select_files_for_zipping(
            [*zipped, *not_zipped],
            tmp_path,
            settings.inclusion_folders_zip,
            settings.exclusion_patterns_zip,
        )

        assert selected == zipped
