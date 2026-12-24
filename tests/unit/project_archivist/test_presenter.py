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
