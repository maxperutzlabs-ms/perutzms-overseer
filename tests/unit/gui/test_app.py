from __future__ import annotations

import pathlib

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QPushButton, QWidget

from perutzms_overseer import config
from perutzms_overseer.apps.fasta_manager.presenter import FastaManagerPresenter
from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.notebook_manager.presenter import NotebookManagerPresenter
from perutzms_overseer.apps.project_archivist.presenter import ProjectArchivistPresenter
from perutzms_overseer.apps.project_manager.presenter import (
    ProjectLoadStatus,
    ProjectManagerPresenter,
)
from perutzms_overseer.apps.rawfile_analyzer.presenter import RawfileAnalyzerPresenter
from perutzms_overseer.gui.app import (
    APP_LIST,
    _create_project_path_updater,
    _load_settings,
)


class LoadedApps:
    """The project manager and all tools, connected as in the app."""

    def __init__(self, monkeypatch: pytest.MonkeyPatch):
        self.fasta = FastaManagerPresenter()
        self.notebook = NotebookManagerPresenter()
        self.rawfile = RawfileAnalyzerPresenter()
        self.archivist = ProjectArchivistPresenter()
        self.project_manager = ProjectManagerPresenter()
        self.shown_errors: list[str] = []
        self.shown_info: list[str] = []
        self.subfolder_questions: list[str] = []
        self.create_subfolders = False

        self.tools = {
            "Fasta Manager": self.fasta,
            "Notebook Manager": self.notebook,
            "Rawfile Analyzer": self.rawfile,
            "Project Archivist": self.archivist,
        }
        for tool in self.tools.values():
            tool.apply_settings({})
        monkeypatch.setattr(
            self.project_manager.view, "show_error", self.shown_errors.append
        )
        monkeypatch.setattr(
            self.project_manager.view, "show_info", self.shown_info.append
        )
        self.update_tools = _create_project_path_updater(
            self.tools,
            self.project_manager.view.show_error,
            self._answer_subfolder_question,
        )
        self.project_manager.connect_on_project_loaded(self.update_tools)

    def _answer_subfolder_question(self, text: str) -> bool:
        self.subfolder_questions.append(text)
        return self.create_subfolders

    def load(self, path: pathlib.Path) -> None:
        self.project_manager.view.project_path_selected.emit(path)
        self.project_manager.view.load_project_requested.emit()

    def create(self, path: pathlib.Path) -> None:
        self.project_manager.view.project_path_selected.emit(path)
        self.project_manager.view.create_project_requested.emit()

    def get_folders(self) -> list[pathlib.Path | None]:
        return [
            self.fasta.model.destination_directory,
            self.notebook.model.destination_directory,
            self.rawfile.model.raw_directory,
            self.archivist.model.project_path,
        ]

    def get_active_project(self) -> str:
        return self.project_manager.view.active_project_label.text()

    def get_status_label(self) -> str:
        return self.project_manager.view.project_status_label.text()

    def get_active_tooltip(self) -> str:
        return self.project_manager.view.project_status_frame.toolTip()


@pytest.fixture
def apps(qapp: QApplication, monkeypatch: pytest.MonkeyPatch) -> LoadedApps:
    return LoadedApps(monkeypatch)


@pytest.mark.unit
class TestAppList:
    @pytest.mark.parametrize("app_key", list(APP_LIST))
    def test_presenter_instantiates_with_empty_settings(
        self, qapp: QApplication, app_key: str
    ):
        app_class, _display_name = APP_LIST[app_key]
        presenter = app_class()
        presenter.apply_settings({})
        assert isinstance(presenter.view, QWidget)

    @pytest.mark.parametrize(
        "app_class",
        [ProjectManagerPresenter, *(app_class for app_class, _ in APP_LIST.values())],
    )
    def test_every_button_has_a_tooltip(
        self, qapp: QApplication, app_class: type[AppPresenterInterface]
    ):
        presenter = app_class()
        buttons = presenter.view.findChildren(QPushButton)
        assert buttons
        assert [button.text() for button in buttons if not button.toolTip()] == []


@pytest.mark.unit
class TestLoadSettings:
    def test_faulty_file_gives_defaults_and_waits_for_the_user(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        config_path = tmp_path / "config.yaml"
        config_path.write_text("fasta_manager: [", encoding="utf-8")
        shown_texts: list[str] = []
        monkeypatch.setattr(config, "get_config_path", lambda: config_path)
        monkeypatch.setattr(
            QMessageBox, "exec", lambda box: shown_texts.append(box.text())
        )

        assert _load_settings(QWidget()) == {}
        assert len(shown_texts) == 1
        assert str(config_path) in shown_texts[0]


@pytest.mark.unit
class TestLoadProject:
    def test_failed_fasta_scan_does_not_keep_other_tools_on_the_previous_project(
        self, apps: LoadedApps, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        def fail() -> None:
            raise PermissionError("access denied")

        old, new = tmp_path / "P1", tmp_path / "P2"
        old.mkdir()
        new.mkdir()
        apps.load(old)
        monkeypatch.setattr(apps.fasta.model, "update_fasta_files_in_destination", fail)
        apps.load(new)

        assert apps.get_folders() == [new] * 4
        assert "P2" in apps.get_active_project()
        assert len(apps.shown_errors) == 1
        assert "Fasta Manager: access denied" in apps.shown_errors[0]

    def test_tools_use_the_project_folder_if_their_subfolder_cannot_be_created(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        apps.create_subfolders = True
        (tmp_path / "data").mkdir()
        for name in ("data/fasta", "data/raw", "notebooks"):
            (tmp_path / name).touch()
        apps.load(tmp_path)
        assert apps.get_folders() == [tmp_path] * 4
        assert len(apps.shown_errors) == 1
        for name in ("data/fasta", "data/raw", "notebooks"):
            assert name in apps.shown_errors[0]
        assert tmp_path.name in apps.get_active_project()

    @pytest.mark.parametrize("accept", [True, False])
    def test_missing_subfolders_are_listed_in_one_question(
        self,
        apps: LoadedApps,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
        accept: bool,
    ):
        (tmp_path / "notebooks").mkdir()
        apps.create_subfolders = accept
        with caplog.at_level("INFO"):
            apps.load(tmp_path)

        assert len(apps.subfolder_questions) == 1
        assert "data/fasta" in apps.subfolder_questions[0]
        assert "data/raw" in apps.subfolder_questions[0]
        assert "notebooks" not in apps.subfolder_questions[0]
        outcome = "were created" if accept else "were not created"
        assert f"{outcome}: data/fasta, data/raw" in caplog.text
        assert (tmp_path / "data").exists() is accept
        assert apps.get_folders() == [
            tmp_path / "data" / "fasta" if accept else tmp_path,
            tmp_path / "notebooks",
            tmp_path / "data" / "raw" if accept else tmp_path,
            tmp_path,
        ]

        # Asks again only if the folders are still missing
        apps.load(tmp_path)
        assert len(apps.subfolder_questions) == (1 if accept else 2)

    @pytest.mark.parametrize("is_full_path", [True, False])
    def test_folder_outside_the_project_is_not_offered(
        self, apps: LoadedApps, tmp_path: pathlib.Path, is_full_path: bool
    ):
        project, outside = tmp_path / "P1", tmp_path / "shared"
        for name in ("notebooks", "data/raw"):
            (project / name).mkdir(parents=True)
        subfolder = str(outside) if is_full_path else "../shared"
        apps.fasta.apply_settings({"fasta_subdirectory": subfolder})
        apps.create_subfolders = True
        apps.load(project)

        assert apps.subfolder_questions == []
        assert not outside.exists()
        assert apps.fasta.model.destination_directory == project

    def test_project_deleted_during_the_question_is_not_created_again(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        project = tmp_path / "P1"
        project.mkdir()

        def delete_project_and_accept(text: str) -> bool:
            project.rmdir()
            return True

        update = _create_project_path_updater(
            apps.tools, apps.shown_errors.append, delete_project_and_accept
        )
        assert update(project) is ProjectLoadStatus.FAILED
        assert not project.exists()

    def test_project_that_disappears_while_loading_does_not_become_active(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        p1, p2 = tmp_path / "P1", tmp_path / "P2"
        p1.mkdir()
        p2.mkdir()
        apps.load(p1)

        apps.project_manager.connect_on_project_loaded(
            lambda path: apps.update_tools(path / "missing")
        )
        apps.load(p2)

        assert not (p2 / "missing").exists()
        assert apps.get_folders() == [p1] * 4
        assert apps.shown_errors[0].count("Project folder not found") == 4
        assert "P1" in apps.get_active_project()
        assert apps.get_active_tooltip() == p1.as_posix()
        assert "not loaded" in apps.get_status_label()

    def test_active_project_is_shown_after_the_tools_are_updated(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        labels = []

        def update_tools(path: pathlib.Path) -> ProjectLoadStatus:
            labels.append(apps.get_active_project())
            return ProjectLoadStatus.LOADED

        apps.project_manager.connect_on_project_loaded(update_tools)
        apps.load(tmp_path)
        assert tmp_path.name not in labels[0]
        assert tmp_path.name in apps.get_active_project()

    def test_active_project_box_tracks_selection_and_loaded_project(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        p1, p2 = tmp_path / "a" / "P1", tmp_path / "b" / "P1"
        p1.mkdir(parents=True)
        p2.mkdir(parents=True)

        # Select before any load
        apps.project_manager.view.project_path_selected.emit(p1)
        assert apps.get_status_label() == "Active project:"
        assert "no project loaded" in apps.get_active_project()
        assert apps.get_active_tooltip() == ""

        # Load first P1
        apps.project_manager.view.load_project_requested.emit()
        assert apps.get_status_label() == "Active project:"
        assert "P1" in apps.get_active_project()
        assert apps.get_active_tooltip() == p1.as_posix()

        # Select another folder with the same name without loading it
        apps.project_manager.view.project_path_selected.emit(p2)
        assert "not loaded" in apps.get_status_label()
        assert "P1" in apps.get_active_project()
        assert apps.get_active_tooltip() == p1.as_posix()

        # Go back to the loaded P1
        apps.project_manager.view.project_path_selected.emit(p1)
        assert apps.get_status_label() == "Active project:"
        assert "P1" in apps.get_active_project()
        assert apps.get_active_tooltip() == p1.as_posix()

    def test_clearing_path_field_clears_selected_path(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        p1, p2 = tmp_path / "P1", tmp_path / "P2"
        p1.mkdir()
        p2.mkdir()
        apps.load(p1)
        apps.project_manager.view.project_path_selected.emit(p2)
        assert "not loaded" in apps.get_status_label()

        path_widget = apps.project_manager.view.project_select_widget
        path_widget.path_edit.clear()
        path_widget.path_edit.editingFinished.emit()

        assert apps.project_manager.model.project_path is None
        assert apps.get_status_label() == "Active project:"
        assert "P1" in apps.get_active_project()
        assert apps.get_active_tooltip() == p1.as_posix()

        apps.project_manager.view.create_project_requested.emit()
        assert len(apps.shown_errors) == 1
        assert "No project folder selected" in apps.shown_errors[0]


@pytest.mark.unit
class TestCreateProject:
    @pytest.mark.parametrize("action", ["create", "load"])
    def test_relative_path_is_refused(
        self,
        apps: LoadedApps,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        action: str,
    ):
        monkeypatch.chdir(tmp_path)
        project = pathlib.Path("relative_project")
        if action == "load":
            (tmp_path / project).mkdir()
            apps.load(project)
        else:
            apps.create(project)
            assert not (tmp_path / project).exists()

        assert apps.get_folders() == [None] * 4
        assert len(apps.shown_errors) == 1
        assert "not a full path" in apps.shown_errors[0]
        assert apps.shown_info == []

    def test_create_project_creates_skeleton_and_loads_it(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        project = tmp_path / "P1"
        apps.create(project)

        assert (project / "data" / "fasta").is_dir()
        assert apps.project_manager.view.project_select_widget.reveal_button.isEnabled()
        assert apps.get_folders() == [
            project / "data" / "fasta",
            project / "notebooks",
            project / "data" / "raw",
            project,
        ]
        assert apps.subfolder_questions == []
        assert "P1" in apps.get_active_project()
        assert apps.shown_errors == []
        assert len(apps.shown_info) == 1

    def test_create_project_with_tool_failure_shows_only_error_dialog(
        self, apps: LoadedApps, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        def fail() -> None:
            raise PermissionError("access denied")

        project = tmp_path / "P1"
        monkeypatch.setattr(apps.fasta.model, "update_fasta_files_in_destination", fail)
        apps.create(project)

        assert (project / "data" / "fasta").is_dir()
        assert "P1" in apps.get_active_project()
        assert len(apps.shown_errors) == 1
        assert "Fasta Manager: access denied" in apps.shown_errors[0]
        assert apps.shown_info == []

    def test_create_project_without_path_shows_error(self, apps: LoadedApps):
        apps.project_manager.view.create_project_requested.emit()

        assert len(apps.shown_errors) == 1
        assert apps.shown_info == []

    def test_create_project_failure_does_not_load_project(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        apps.create(tmp_path / "missing" / "P1")

        assert apps.get_folders() == [None] * 4
        assert len(apps.shown_errors) == 1
        assert apps.shown_info == []

    def test_create_project_in_nonempty_folder_declined_changes_nothing(
        self, apps: LoadedApps, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        project = tmp_path / "P1"
        project.mkdir()
        (project / "notes.txt").write_text("keep", encoding="utf-8")
        questions: list[str] = []

        def decline(text: str) -> bool:
            questions.append(text)
            return False

        monkeypatch.setattr(apps.project_manager.view, "confirm_add_folders", decline)
        apps.create(project)

        assert len(questions) == 1
        assert not (project / "data").exists()
        assert apps.get_folders() == [None] * 4
        assert apps.shown_errors == []
        assert apps.shown_info == []

    def test_create_project_in_nonempty_folder_accepted_creates_and_loads(
        self, apps: LoadedApps, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        project = tmp_path / "P1"
        project.mkdir()
        existing = project / "notes.txt"
        existing.write_text("keep", encoding="utf-8")
        monkeypatch.setattr(
            apps.project_manager.view, "confirm_add_folders", lambda text: True
        )
        apps.create(project)

        assert existing.exists()
        assert (project / "data" / "raw").is_dir()
        assert "P1" in apps.get_active_project()
        assert apps.shown_errors == []
        assert len(apps.shown_info) == 1

    def test_create_project_in_empty_folder_does_not_ask(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        project = tmp_path / "P1"
        project.mkdir()
        apps.create(project)

        assert (project / "data" / "raw").is_dir()
        assert "P1" in apps.get_active_project()
        assert apps.shown_errors == []
        assert len(apps.shown_info) == 1
