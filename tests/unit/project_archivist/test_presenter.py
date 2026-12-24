from __future__ import annotations

import pathlib
import sys

import pytest
from PySide6.QtWidgets import QApplication

from perutzms_overseer.apps.project_archivist.presenter import ProjectArchivistPresenter


@pytest.mark.unit
class TestProjectArchivistPresenter:
    def test_failed_archiving_shows_one_error_with_the_cause(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        def fail() -> None:
            raise PermissionError("table.tsv is locked")

        presenter = ProjectArchivistPresenter()
        presenter.model.project_path = tmp_path
        presenter.model.archive_path = tmp_path
        shown_errors: list[str] = []
        uncaught_errors: list[object] = []
        monkeypatch.setattr(presenter.model, "archive_project", fail)
        monkeypatch.setattr(presenter.view, "show_info", lambda message: None)
        monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
        monkeypatch.setattr(
            sys, "excepthook", lambda *error: uncaught_errors.append(error)
        )

        presenter.view.create_archive_requested.emit()

        assert len(shown_errors) == 1
        assert "table.tsv is locked" in shown_errors[0]
        assert uncaught_errors == []

    def test_archive_button_needs_a_project_and_a_destination(
        self, qapp: QApplication, tmp_path: pathlib.Path
    ):
        project, other_project = tmp_path / "P1", tmp_path / "P2"
        project.mkdir()
        other_project.mkdir()
        presenter = ProjectArchivistPresenter()
        button = presenter.view.create_archive_button
        assert not button.isEnabled()
        presenter.view.project_select_widget.set_path(project)
        assert not button.isEnabled()
        presenter.view.destination_select_widget.set_path(tmp_path)
        assert button.isEnabled()
        presenter.update_project_path(other_project)
        assert not button.isEnabled()

    def test_missing_destination_shows_one_error_and_does_not_archive(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = ProjectArchivistPresenter()
        presenter.model.project_path = tmp_path
        shown_infos: list[str] = []
        shown_errors: list[str] = []
        monkeypatch.setattr(presenter.view, "show_info", shown_infos.append)
        monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
        presenter.view.create_archive_requested.emit()
        assert len(shown_errors) == 1
        assert shown_infos == []

    def test_success_message_names_the_new_archive_folder(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        project, destination = tmp_path / "P1", tmp_path / "archive"
        project.mkdir()
        destination.mkdir()
        presenter = ProjectArchivistPresenter()
        presenter.model.project_path = project
        presenter.model.archive_path = destination
        shown: list[str] = []
        monkeypatch.setattr(presenter.view, "show_info", shown.append)
        presenter.view.create_archive_requested.emit()
        assert str(destination / "P1") in shown[-1]
