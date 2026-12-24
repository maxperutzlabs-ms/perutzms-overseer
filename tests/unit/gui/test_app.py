from __future__ import annotations

import pathlib

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QWidget

from perutzms_overseer import config
from perutzms_overseer.apps.fasta_manager.presenter import FastaManagerPresenter
from perutzms_overseer.apps.notebook_manager.presenter import NotebookManagerPresenter
from perutzms_overseer.apps.project_archivist.presenter import ProjectArchivistPresenter
from perutzms_overseer.apps.project_manager.presenter import ProjectManagerPresenter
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
        self.project_manager.connect_on_project_loaded(
            _create_project_path_updater(
                self.tools, self.project_manager.view.show_error
            )
        )

    def load(self, path: pathlib.Path) -> None:
        self.project_manager.view.project_path_selected.emit(path)
        self.project_manager.view.load_project_requested.emit()

    def get_folders(self) -> list[pathlib.Path | None]:
        return [
            self.fasta.model.destination_directory,
            self.notebook.model.destination_directory,
            self.rawfile.model.raw_directory,
            self.archivist.model.project_path,
        ]

    def get_active_project(self) -> str:
        return self.project_manager.view.active_project_label.text()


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

    def test_tools_use_the_project_folder_if_a_file_has_the_name_of_their_subfolder(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        (tmp_path / "data").mkdir()
        for name in ("data/fasta", "data/raw", "notebooks"):
            (tmp_path / name).touch()
        apps.load(tmp_path)
        assert apps.get_folders() == [tmp_path] * 4

    def test_project_that_disappears_while_loading_does_not_become_active(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        update = _create_project_path_updater(apps.tools, apps.shown_errors.append)
        apps.project_manager.connect_on_project_loaded(
            lambda path: update(path / "missing")
        )
        label = apps.get_active_project()
        apps.load(tmp_path)

        assert apps.get_folders() == [None] * 4
        assert apps.shown_errors[0].count("Project folder not found") == 4
        assert apps.get_active_project() == label

    def test_active_project_is_shown_after_the_tools_are_updated(
        self, apps: LoadedApps, tmp_path: pathlib.Path
    ):
        labels = []

        def update_tools(path: pathlib.Path) -> bool:
            labels.append(apps.get_active_project())
            return True

        apps.project_manager.connect_on_project_loaded(update_tools)
        apps.load(tmp_path)
        assert tmp_path.name not in labels[0]
        assert tmp_path.name in apps.get_active_project()
