from __future__ import annotations

import _winapi
import datetime
import os
import pathlib
import stat
import zipfile
from collections.abc import Callable

import nbformat.v4
import pytest

from perutzms_overseer.apps.project_archivist import model as model_module
from perutzms_overseer.apps.project_archivist.model import (
    ArchiveCancelledError,
    ProjectArchivistModel,
    _select_files_for_zipping,
    _select_files_from_project,
    create_archive,
    delete_incomplete_folder,
    is_incomplete_folder_finished,
)
from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings


def _is_archived_by_default(project_path: pathlib.Path, relative_path: str) -> bool:
    file_path = project_path / relative_path
    file_path.parent.mkdir(parents=True)
    file_path.write_bytes(b"x")
    exclusion_patterns = ProjectArchivistSettings().exclusion_patterns_archive
    files, _, _ = _select_files_from_project(project_path, exclusion_patterns)
    return file_path in [file.path for file in files]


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


@pytest.fixture
def project(model: ProjectArchivistModel) -> pathlib.Path:
    assert model.project_path is not None
    return model.project_path


@pytest.fixture
def destination(model: ProjectArchivistModel) -> pathlib.Path:
    assert model.archive_path is not None
    return model.archive_path


def _folder_content(folder: pathlib.Path) -> dict[str, bytes | None]:
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        if path.is_file()
        else None
        for path in folder.rglob("*")
    }


def _damage(path: pathlib.Path) -> None:
    content = bytearray(path.read_bytes())
    content[len(content) // 2] ^= 0xFF
    path.write_bytes(content)


def _truncate(path: pathlib.Path) -> None:
    path.write_bytes(path.read_bytes()[:-1])


@pytest.mark.unit
class TestScanProject:
    def test_files_are_planned_with_sizes_and_nothing_is_written(
        self,
        model: ProjectArchivistModel,
        project: pathlib.Path,
        tmp_path: pathlib.Path,
    ):
        (project / "data" / "raw" / "run2.d").mkdir(parents=True)
        (project / "data" / "raw" / "run1.raw").write_bytes(b"raw")
        before = _folder_content(tmp_path)

        plan = model.scan_project()

        assert [(f.path, f.size) for f in plan.files_to_copy] == [
            (project / "notes.txt", 5)
        ]
        assert [(f.path, f.size) for f in plan.files_to_zip] == [
            (project / "data" / "table.tsv", 5)
        ]
        assert [(f.path, f.size) for f in plan.skipped_files] == [
            (project / "data" / "raw" / "run1.raw", 3)
        ]
        assert plan.skipped_folders == [project / "data" / "raw" / "run2.d"]
        assert _folder_content(tmp_path) == before

    def test_link_to_another_folder_is_reported_as_skipped(
        self,
        model: ProjectArchivistModel,
        project: pathlib.Path,
        tmp_path: pathlib.Path,
    ):
        (tmp_path / "other").mkdir()
        (tmp_path / "other" / "table.tsv").write_text("other")
        _winapi.CreateJunction(str(tmp_path / "other"), str(project / "data" / "link"))
        plan = model.scan_project()
        assert plan.skipped_folders == [project / "data" / "link"]
        assert [file.path.name for file in plan.files_to_zip] == ["table.tsv"]

    def test_unreadable_folder_stops_the_scan(
        self,
        model: ProjectArchivistModel,
        project: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        scandir = os.scandir

        def fail_for_data(path: str):
            if pathlib.Path(path) == project / "data":
                raise PermissionError(13, "Access is denied", path)
            return scandir(path)

        monkeypatch.setattr(os, "scandir", fail_for_data)
        with pytest.raises(PermissionError, match="data"):
            model.scan_project()

    def test_cancel_stops_the_scan(self, model: ProjectArchivistModel):
        answers = iter([False, True])
        with pytest.raises(ArchiveCancelledError):
            model.scan_project(lambda: next(answers))


@pytest.mark.unit
class TestCreateArchive:
    @pytest.fixture(autouse=True)
    def no_rename_pause(self, monkeypatch: pytest.MonkeyPatch):
        monkeypatch.setattr(model_module, "_RENAME_PAUSE_SECONDS", 0)

    def test_archive_is_compressed_and_the_project_stays_unchanged(
        self, model: ProjectArchivistModel, project: pathlib.Path
    ):
        (project / "data" / "large.tsv").write_bytes(b"0" * 100_000)
        nbformat.write(nbformat.v4.new_notebook(), project / "analysis.ipynb")
        os.utime(project / "notes.txt", (0, 0))
        os.utime(project / "data" / "table.tsv", (0, 0))
        before = _folder_content(project)

        archive = create_archive(model.scan_project())

        assert _folder_content(project) == before
        assert (archive / "notes.txt").stat().st_mtime == 0
        assert len(list(archive.glob("analysis_*.html"))) == 1
        with zipfile.ZipFile(archive / "P1.zip") as zip_file:
            assert zip_file.read("data/table.tsv") == b"table"
            large_file = zip_file.getinfo("data/large.tsv")
            assert large_file.compress_size < large_file.file_size == 100_000

    def test_summary_lists_what_is_missing_and_a_damaged_notebook_does_not_stop(
        self, model: ProjectArchivistModel, project: pathlib.Path
    ):
        (project / "data" / "raw" / "run2.d").mkdir(parents=True)
        (project / "data" / "raw" / "run1.raw").write_bytes(b"raw")
        (project / "damaged.ipynb").write_text("")

        archive = create_archive(model.scan_project())

        assert (archive / "damaged.ipynb").exists()
        summary = (archive / "archive_summary.txt").read_text(encoding="utf-8")
        for name in (
            str(project),
            "data/raw/run1.raw",
            "data/raw/run2.d",
            "damaged.ipynb",
        ):
            assert name in summary

    def test_files_of_a_restored_archive_are_kept(
        self, model: ProjectArchivistModel, project: pathlib.Path
    ):
        for name in ("P1.zip", "archive_summary.txt"):
            (project / name).write_text("old")
        archive = create_archive(model.scan_project())
        for name in ("P1.zip", "archive_summary.txt"):
            assert (archive / name).read_text() == "old"
        assert zipfile.is_zipfile(archive / "P1_2.zip")
        assert (archive / "archive_summary_2.txt").exists()

    @pytest.mark.parametrize(
        "stage",
        [
            "_copy_files",
            "_convert_notebooks",
            "_zip_files",
            "_check_zip",
            "_create_summary",
        ],
    )
    def test_failure_leaves_only_the_incomplete_folder(
        self,
        model: ProjectArchivistModel,
        destination: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        stage: str,
    ):
        def fail(*args: object) -> None:
            raise OSError("The network is gone")

        monkeypatch.setattr(model_module, stage, fail)
        with pytest.raises(OSError, match="The network is gone"):
            create_archive(model.scan_project())
        assert [path.name for path in destination.iterdir()] == ["P1.incomplete"]

    @pytest.mark.parametrize(
        ("name", "harm"),
        [("notes.txt", _truncate), ("P1.zip", _truncate), ("P1.zip", _damage)],
    )
    def test_harmed_file_in_the_archive_is_found(
        self,
        model: ProjectArchivistModel,
        project: pathlib.Path,
        destination: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        name: str,
        harm: Callable[[pathlib.Path], None],
    ):
        # Large, so that the middle of the zip file is content of this file
        (project / "data" / "random.bin").write_bytes(os.urandom(10_000))
        zip_files = model_module._zip_files

        def zip_and_harm(*args) -> dict[str, int]:
            sizes = zip_files(*args)
            harm(destination / "P1.incomplete" / name)
            return sizes

        monkeypatch.setattr(model_module, "_zip_files", zip_and_harm)
        with pytest.raises(OSError, match=name):
            create_archive(model.scan_project())
        assert not (destination / "P1").exists()

    def test_existing_incomplete_folder_is_refused_and_kept(
        self, model: ProjectArchivistModel, destination: pathlib.Path
    ):
        (destination / "P1.incomplete").mkdir()
        (destination / "P1.incomplete" / "notes.txt").write_text("old")
        before = _folder_content(destination)
        with pytest.raises(FileExistsError):
            create_archive(model.scan_project())
        assert _folder_content(destination) == before

    def test_cancel_works_within_a_file(
        self,
        model: ProjectArchivistModel,
        destination: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        monkeypatch.setattr(model_module, "_CHUNK_SIZE", 2)
        reports: list[tuple[str, int, int]] = []
        with pytest.raises(ArchiveCancelledError):
            create_archive(
                model.scan_project(),
                lambda *report: reports.append(report),
                lambda: len(reports) == 2,
            )
        assert [(done, total) for _, done, total in reports] == [(0, 5), (2, 5)]
        assert [path.name for path in destination.iterdir()] == ["P1.incomplete"]

    @pytest.mark.parametrize(
        ("failures", "final_name"), [(2, "P1"), (100, "P1.incomplete")]
    )
    def test_rename_is_tried_again_and_a_final_failure_is_explained(
        self,
        model: ProjectArchivistModel,
        destination: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        failures: int,
        final_name: str,
    ):
        rename = pathlib.Path.rename
        attempts: list[pathlib.Path] = []

        def fail_at_first(path: pathlib.Path, target: pathlib.Path) -> pathlib.Path:
            attempts.append(path)
            if len(attempts) <= failures:
                raise PermissionError("in use")
            return rename(path, target)

        monkeypatch.setattr(pathlib.Path, "rename", fail_at_first)
        if final_name == "P1":
            create_archive(model.scan_project())
        else:
            with pytest.raises(OSError, match="archive is complete"):
                create_archive(model.scan_project())
        assert [path.name for path in destination.iterdir()] == [final_name]
        assert (destination / final_name / "archive_summary.txt").exists()

    def test_existing_archives_are_kept_and_new_ones_get_the_date_and_a_counter(
        self, model: ProjectArchivistModel
    ):
        assert model.project_path is not None and model.archive_path is not None
        notes_path = model.project_path / "notes.txt"
        folders = []
        for run in range(4):
            notes_path.write_text(f"run {run}")
            folders.append(create_archive(model.scan_project()))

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
            ("projects/P1.incomplete/P1", "projects"),
        ],
        ids=[
            "target-is-project",
            "in-project",
            "deeper",
            "unresolved",
            "contains",
            "incomplete-contains",
        ],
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
        if project == "projects/P1.incomplete/P1":
            (tmp_path / "projects" / "P1").rename(tmp_path / "projects" / "P2")
            (tmp_path / project).mkdir(parents=True)
        model.project_path = tmp_path / project
        model.archive_path = tmp_path / destination
        before = sorted(tmp_path.rglob("*"))
        with pytest.raises(ValueError):
            model.scan_project()
        assert sorted(tmp_path.rglob("*")) == before

    @pytest.mark.parametrize("missing", ["project_path", "archive_path"])
    def test_missing_folder_is_refused_and_nothing_is_written(
        self, model: ProjectArchivistModel, tmp_path: pathlib.Path, missing: str
    ):
        setattr(model, missing, tmp_path / "missing")
        before = sorted(tmp_path.rglob("*"))
        with pytest.raises(NotADirectoryError):
            model.scan_project()
        assert sorted(tmp_path.rglob("*")) == before

    def test_whole_drive_is_refused(self, model: ProjectArchivistModel):
        assert model.project_path is not None
        model.project_path = pathlib.Path(model.project_path.anchor)
        with pytest.raises(ValueError):
            model.determine_target_folder()


@pytest.mark.unit
class TestIsIncompleteFolderFinished:
    @pytest.mark.parametrize("is_restored_project", [False, True])
    @pytest.mark.parametrize(
        ("failing_stage", "expected"),
        [("_check_zip", False), ("_rename_finished_archive", True)],
    )
    def test_only_a_missing_rename_counts_as_finished(
        self,
        model: ProjectArchivistModel,
        project: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        failing_stage: str,
        expected: bool,
        is_restored_project: bool,
    ):
        def fail(*args: object) -> None:
            raise OSError("failed")

        if is_restored_project:
            (project / "archive_summary.txt").write_text("old")
        monkeypatch.setattr(model_module, failing_stage, fail)
        plan = model.scan_project()
        with pytest.raises(OSError, match="failed"):
            create_archive(plan)
        assert is_incomplete_folder_finished(plan) == expected


@pytest.mark.unit
class TestDeleteIncompleteFolder:
    def test_read_only_files_are_deleted_and_other_folders_are_kept(
        self, model: ProjectArchivistModel, destination: pathlib.Path
    ):
        plan = model.scan_project()
        for name in ("P1.incomplete", "P1_2026-01-01.incomplete"):
            (destination / name / "data").mkdir(parents=True)
            for file_name in ("data/table.tsv", "archive_summary.txt"):
                (destination / name / file_name).write_text("old")
                (destination / name / file_name).chmod(stat.S_IREAD)
        delete_incomplete_folder(plan)
        assert [path.name for path in destination.iterdir()] == [
            "P1_2026-01-01.incomplete"
        ]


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
