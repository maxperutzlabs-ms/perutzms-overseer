from __future__ import annotations

import _winapi
import datetime
import pathlib
import sys
from collections.abc import Callable

import pytest
from PySide6.QtWidgets import QAbstractButton, QApplication, QMessageBox

from perutzms_overseer.apps.project_archivist.presenter import ProjectArchivistPresenter
from perutzms_overseer.apps.project_archivist.view import ProjectArchivistView


@pytest.fixture
def presenter_with_project(
    qapp: QApplication, tmp_path: pathlib.Path
) -> ProjectArchivistPresenter:
    """A presenter with the project `P1` and the destination `archive`."""
    (tmp_path / "archive").mkdir()
    (tmp_path / "P1" / "data" / "raw").mkdir(parents=True)
    (tmp_path / "P1" / "notes.txt").write_text("notes")
    (tmp_path / "P1" / "data" / "raw" / "run1.raw").write_bytes(b"raw")
    presenter = ProjectArchivistPresenter()
    presenter.apply_settings({})
    presenter.model.project_path = tmp_path / "P1"
    presenter.model.archive_path = tmp_path / "archive"
    return presenter


def _find_button(box: QMessageBox, text: str) -> QAbstractButton:
    return next(button for button in box.buttons() if button.text() == text)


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
        monkeypatch.setattr(presenter.model, "scan_project", fail)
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

    def test_confirmed_archiving_replaces_the_mentioned_incomplete_folder(
        self,
        presenter_with_project: ProjectArchivistPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = presenter_with_project
        destination = tmp_path / "archive"
        (destination / "P1.incomplete").mkdir()
        (destination / "P1.incomplete" / "old.txt").write_text("old")
        texts: list[str] = []
        shown: list[str] = []

        def confirm(text: str, details: str) -> bool:
            texts.append(text)
            return True

        monkeypatch.setattr(presenter.view, "confirm_archiving", confirm)
        monkeypatch.setattr(presenter.view, "show_info", shown.append)
        presenter.view.create_archive_requested.emit()

        assert str(destination / "P1.incomplete") in texts[0]
        assert [path.name for path in destination.iterdir()] == ["P1"]
        assert not (destination / "P1" / "old.txt").exists()
        assert len(shown) == 1
        assert str(destination / "P1") in shown[0]

    def test_cancelled_confirmation_changes_nothing(
        self,
        presenter_with_project: ProjectArchivistPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = presenter_with_project
        (tmp_path / "archive" / "P1").mkdir()
        dated_name = f"P1_{datetime.date.today()}"
        (tmp_path / "archive" / f"{dated_name}.incomplete").mkdir()
        before = sorted(tmp_path.rglob("*"))
        requests: list[tuple[str, str]] = []

        def cancel(text: str, details: str) -> bool:
            requests.append((text, details))
            return False

        monkeypatch.setattr(presenter.view, "confirm_archiving", cancel)
        presenter.view.create_archive_requested.emit()

        assert sorted(tmp_path.rglob("*")) == before
        [(text, details)] = requests
        for expected in (
            str(tmp_path / "P1"),
            str(tmp_path / "archive" / dated_name),
            "Files to copy: 1 (5 bytes)",
            "Files to zip: 0 (0 bytes)",
            "Skipped files: 1",
            f"{tmp_path / 'archive' / 'P1'} exists already",
        ):
            assert expected in text
        assert "data/raw/run1.raw" in details

    def test_confirmation_warns_before_a_complete_archive_is_deleted(
        self,
        presenter_with_project: ProjectArchivistPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = presenter_with_project
        (tmp_path / "archive" / "P1.incomplete").mkdir()
        (tmp_path / "archive" / "P1.incomplete" / "archive_summary.txt").touch()
        texts: list[str] = []
        monkeypatch.setattr(
            presenter.view,
            "confirm_archiving",
            lambda text, details: texts.append(text),
        )
        presenter.view.create_archive_requested.emit()
        assert "WARNING" in texts[0]

    def test_link_named_like_the_incomplete_folder_is_refused_and_kept(
        self,
        presenter_with_project: ProjectArchivistPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = presenter_with_project
        (tmp_path / "other").mkdir()
        (tmp_path / "other" / "archive_summary.txt").write_text("other")
        link = tmp_path / "archive" / "P1.incomplete"
        _winapi.CreateJunction(str(tmp_path / "other"), str(link))
        shown_errors: list[str] = []
        monkeypatch.setattr(
            presenter.view, "confirm_archiving", lambda text, details: True
        )
        monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
        presenter.view.create_archive_requested.emit()
        assert len(shown_errors) == 1
        assert link.is_junction()
        assert (tmp_path / "other" / "archive_summary.txt").exists()

    def test_incomplete_folder_that_appears_during_the_confirmation_is_kept(
        self,
        presenter_with_project: ProjectArchivistPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        presenter = presenter_with_project
        new_folder = tmp_path / "archive" / "P1.incomplete"
        shown_errors: list[str] = []

        def confirm(text: str, details: str) -> bool:
            new_folder.mkdir()
            return True

        monkeypatch.setattr(presenter.view, "confirm_archiving", confirm)
        monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
        presenter.view.create_archive_requested.emit()
        assert len(shown_errors) == 1
        assert new_folder.exists()


@pytest.mark.unit
class TestConfirmArchiving:
    @pytest.mark.parametrize(
        ("action", "expected"),
        [
            (lambda box: box.close(), False),
            (lambda box: box.defaultButton().click(), False),
            (lambda box: _find_button(box, "Start archiving").click(), True),
        ],
        ids=["close", "default", "start"],
    )
    def test_only_the_start_button_confirms(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        action: Callable[[QMessageBox], object],
        expected: bool,
    ):
        def show_and_act(box: QMessageBox) -> None:
            box.show()
            action(box)

        monkeypatch.setattr(QMessageBox, "exec", show_and_act)
        view = ProjectArchivistView()
        assert view.confirm_archiving("text", "details") is expected
