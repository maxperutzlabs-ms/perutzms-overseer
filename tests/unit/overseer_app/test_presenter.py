from __future__ import annotations

import os
import pathlib

import pytest
from PySide6.QtWidgets import QApplication, QPushButton

from perutzms_overseer import config
from perutzms_overseer.apps.project_archivist.presenter import ProjectArchivistPresenter
from perutzms_overseer.overseer_app.presenter import OverseerPresenter


@pytest.fixture
def config_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    path = tmp_path / "0.4" / "config.yaml"
    monkeypatch.setattr(config, "get_config_path", lambda: path)
    monkeypatch.setattr(config, "get_log_path", lambda: tmp_path / "overseer.log")
    return path


@pytest.fixture
def presenter(qapp: QApplication) -> OverseerPresenter:
    return OverseerPresenter()


def _click(presenter: OverseerPresenter, text: str) -> None:
    buttons = presenter.view.log_panel.findChildren(QPushButton)
    next(button for button in buttons if button.text() == text).click()


@pytest.mark.unit
class TestOpenButtons:
    def test_open_the_created_settings_file_and_the_log_folder(
        self,
        presenter: OverseerPresenter,
        config_path: pathlib.Path,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        opened: list[tuple[object, str]] = []
        monkeypatch.setattr(
            os, "startfile", lambda path, arguments="": opened.append((path, arguments))
        )
        _click(presenter, "Open settings")
        _click(presenter, "Open log folder")
        assert opened == [("notepad.exe", f'"{config_path}"'), (tmp_path, "")]
        assert config_path.is_file()

    @pytest.mark.parametrize("button_text", ["Open settings", "Open log folder"])
    def test_failure_is_shown(
        self,
        presenter: OverseerPresenter,
        config_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        button_text: str,
    ):
        def fail(*args: object, **kwargs: object) -> None:
            raise OSError("not found")

        shown_errors: list[str] = []
        monkeypatch.setattr(os, "startfile", fail)
        monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
        _click(presenter, button_text)
        assert len(shown_errors) == 1
        assert "not found" in shown_errors[0]


@pytest.mark.unit
class TestRegisterApp:
    def test_first_app_is_selected_and_shown(self, presenter: OverseerPresenter):
        first, second = ProjectArchivistPresenter(), ProjectArchivistPresenter()
        presenter.register_app(first, "First")
        presenter.register_app(second, "Second")
        selected = presenter.view.app_toolbar.selectedItems()
        assert [item.text() for item in selected] == ["First"]
        assert presenter.view.app_container.currentWidget() is first.view


@pytest.mark.unit
class TestCloseWindow:
    @pytest.mark.parametrize("answer", [True, False])
    def test_app_can_keep_the_window_open(
        self,
        presenter: OverseerPresenter,
        monkeypatch: pytest.MonkeyPatch,
        answer: bool,
    ):
        app = ProjectArchivistPresenter()
        monkeypatch.setattr(app, "confirm_close", lambda: answer)
        presenter.register_app(app, "Project Archivist")
        assert presenter.view.close() is answer
