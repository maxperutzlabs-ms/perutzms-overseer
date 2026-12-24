from __future__ import annotations

import datetime
import pathlib
import zipfile

import pytest

from perutzms_overseer.apps.project_archivist.model import (
    ProjectArchivistModel,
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


@pytest.fixture
def model(tmp_path: pathlib.Path) -> ProjectArchivistModel:
    """A model with the project `P1` and an empty destination folder."""
    model = ProjectArchivistModel()
    model.apply_settings({})
    model.project_path = tmp_path / "projects" / "P1"
    model.archive_path = tmp_path / "archive"
    (model.project_path / "data").mkdir(parents=True)
    (model.project_path / "notes.txt").write_text("notes")
    (model.project_path / "data" / "table.tsv").write_text("table")
    model.archive_path.mkdir()
    return model


@pytest.mark.unit
class TestArchiveProject:
    def test_existing_archives_are_kept_and_new_ones_get_the_date_and_a_counter(
        self, model: ProjectArchivistModel
    ):
        assert model.project_path is not None and model.archive_path is not None
        notes_path = model.project_path / "notes.txt"
        folders = []
        for run in range(4):
            notes_path.write_text(f"run {run}")
            folders.append(model.archive_project())

        dated_name = f"P1_{datetime.date.today()}"
        names = ["P1", dated_name, f"{dated_name}_2", f"{dated_name}_3"]
        assert folders == [model.archive_path / name for name in names]
        for run, folder in enumerate(folders):
            assert (folder / "notes.txt").read_text() == f"run {run}"
            with zipfile.ZipFile(folder / f"{folder.name}.zip") as archive:
                assert archive.namelist() == ["data/table.tsv"]

    @pytest.mark.parametrize(
        ("project", "destination"),
        [
            ("projects/P1", "projects"),
            ("projects/P1", "projects/P1"),
            ("projects/P1", "projects/P1/data"),
            ("projects/P1", "projects/other/../P1/data"),
            ("projects/P1/data/P1", "projects"),
        ],
        ids=["target-is-project", "in-project", "deeper", "unresolved", "contains"],
    )
    def test_overlap_with_the_project_is_refused_and_nothing_is_written(
        self,
        model: ProjectArchivistModel,
        tmp_path: pathlib.Path,
        project: str,
        destination: str,
    ):
        (tmp_path / "projects" / "other").mkdir()
        (tmp_path / "projects" / "P1" / "data" / "P1").mkdir()
        model.project_path = tmp_path / project
        model.archive_path = tmp_path / destination
        before = sorted(tmp_path.rglob("*"))
        with pytest.raises(ValueError):
            model.archive_project()
        assert sorted(tmp_path.rglob("*")) == before

    @pytest.mark.parametrize("missing", ["project_path", "archive_path"])
    def test_missing_folder_is_refused_and_nothing_is_written(
        self, model: ProjectArchivistModel, tmp_path: pathlib.Path, missing: str
    ):
        setattr(model, missing, tmp_path / "missing")
        before = sorted(tmp_path.rglob("*"))
        with pytest.raises(NotADirectoryError):
            model.archive_project()
        assert sorted(tmp_path.rglob("*")) == before

    def test_whole_drive_is_refused(self, model: ProjectArchivistModel):
        assert model.project_path is not None
        model.project_path = pathlib.Path(model.project_path.anchor)
        with pytest.raises(ValueError):
            model.determine_target_folder()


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
