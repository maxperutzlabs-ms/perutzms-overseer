from __future__ import annotations

import io
import logging
import os
import pathlib

import profasta
import pytest
import requests
from PySide6.QtCore import Qt
from PySide6.QtWidgets import QApplication

from perutzms_overseer.apps.fasta_manager.presenter import FastaManagerPresenter
from perutzms_overseer.apps.fasta_manager.settings import FastaManagerSettings

DEFAULT_REGEX = FastaManagerSettings().regex_pattern


def create_project(root: pathlib.Path, *fasta_names: str) -> pathlib.Path:
    fasta_directory = root / "data" / "fasta"
    fasta_directory.mkdir(parents=True)
    for name in fasta_names:
        path = fasta_directory / name
        path.write_text(">sp|P1|A\nPEPTIDE\n", encoding="utf-8")
    return root


def fail(*args: object) -> None:
    raise PermissionError("access denied")


def untick(presenter: FastaManagerPresenter, name: str) -> None:
    [item] = presenter.view.file_list.findItems(name, Qt.MatchFlag.MatchExactly)
    item.setCheckState(Qt.CheckState.Unchecked)


@pytest.fixture
def shown_errors() -> list[str]:
    return []


@pytest.fixture
def presenter(
    qapp: QApplication, monkeypatch: pytest.MonkeyPatch, shown_errors: list[str]
) -> FastaManagerPresenter:
    presenter = FastaManagerPresenter()
    monkeypatch.setattr(presenter.view, "show_error", shown_errors.append)
    monkeypatch.setattr(presenter.view, "show_info", lambda message: None)
    presenter.apply_settings({})
    return presenter


@pytest.mark.unit
class TestFastaManagerPresenter:
    def test_failed_scan_does_not_combine_proteins_of_the_previous_project(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        combined_path = tmp_path / "combined.fasta"
        presenter.update_project_path(create_project(tmp_path / "P1", "old.fasta"))
        assert presenter.view.get_selected_files() == ["old.fasta"]

        monkeypatch.setattr(presenter.model, "update_fasta_files_in_destination", fail)
        with pytest.raises(PermissionError):
            presenter.update_project_path(create_project(tmp_path / "P2", "new.fasta"))
        presenter.view.combine_fasta.emit(str(combined_path))

        assert presenter.view.get_selected_files() == []
        assert presenter.model.fasta_files_in_destination == []
        assert not combined_path.exists()

    @pytest.mark.parametrize("fasta_names", [["new.fasta"], []])
    def test_loading_another_project_lists_only_its_files(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        fasta_names: list[str],
    ):
        presenter.update_project_path(create_project(tmp_path / "P1", "old.fasta"))
        presenter.update_project_path(create_project(tmp_path / "P2", *fasta_names))
        assert presenter.view.get_selected_files() == fasta_names

    def test_loading_the_same_project_again_repeats_a_failed_scan(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        project = create_project(tmp_path / "P1", "a.fasta")
        with monkeypatch.context() as context:
            context.setattr(presenter.model, "update_fasta_files_in_destination", fail)
            with pytest.raises(PermissionError):
                presenter.update_project_path(project)
        presenter.update_project_path(project)
        assert presenter.view.get_selected_files() == ["a.fasta"]

    @pytest.mark.parametrize(
        ("pattern", "expected"),
        [(r".*\.fas$", r".*\.fas$"), ("*.fasta", DEFAULT_REGEX)],
    )
    def test_regex_from_the_settings_is_used_only_if_valid_and_opens_no_dialog(
        self,
        presenter: FastaManagerPresenter,
        shown_errors: list[str],
        pattern: str,
        expected: str,
    ):
        presenter.apply_settings({"regex_pattern": pattern})
        assert presenter.model.regex_pattern == expected
        assert shown_errors == []

    def test_unreadable_fasta_file_gives_a_warning(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        caplog: pytest.LogCaptureFixture,
    ):
        monkeypatch.setattr(profasta.io, "parse_fasta", fail)
        with caplog.at_level(logging.WARNING):
            presenter.update_project_path(
                create_project(tmp_path / "P1", "locked.fasta")
            )

        assert "locked.fasta" in caplog.text
        assert presenter.view.get_selected_files() == ["locked.fasta"]

    def test_invalid_repository_path_logs_warning(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
    ):
        missing = tmp_path / "missing_repo"
        with caplog.at_level(logging.WARNING):
            presenter.apply_settings({"repository_path": str(missing)})

        assert str(missing) in caplog.text

    def test_contaminants_checks_destination_before_network(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        shown_errors: list[str],
    ):
        called = False

        def fake_get(*args: object, **kwargs: object) -> requests.Response:
            nonlocal called
            called = True
            raise AssertionError("network must not be called")

        monkeypatch.setattr(requests, "get", fake_get)
        presenter.view.add_contaminants_button.click()
        assert not called
        assert shown_errors

        project = create_project(tmp_path / "P1", "contaminants_2026_01.fasta")
        shown_info: list[str] = []
        monkeypatch.setattr(presenter.view, "show_info", shown_info.append)
        presenter.apply_settings(
            {
                "contaminants_github_url": (
                    "https://example.org/contaminants_2026_01.fasta"
                )
            }
        )
        presenter.update_project_path(project)
        presenter.view.add_contaminants_button.click()
        assert not called
        assert len(shown_info) == 1
        assert "already exists" in shown_info[0]

    @pytest.mark.parametrize(
        ("failure", "expected_fragment"),
        [
            ("404", "contaminants_github_url"),
            ("timeout", "timed out"),
            ("connection", "connection failed"),
            ("invalid_url", "contaminants_github_url"),
            ("save", "save"),
        ],
    )
    def test_contaminants_download_explains_failure_reason(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        shown_errors: list[str],
        failure: str,
        expected_fragment: str,
    ):
        project = create_project(tmp_path / "P1")
        presenter.apply_settings(
            {
                "contaminants_github_url": (
                    "https://example.org/contaminants_2026_01.fasta"
                )
            }
        )
        presenter.update_project_path(project)

        def fake_get(*args: object, **kwargs: object) -> requests.Response:
            if failure == "404":
                response = requests.Response()
                response.status_code = 404
                return response
            if failure == "timeout":
                raise requests.exceptions.ReadTimeout("timed out")
            if failure == "connection":
                raise requests.exceptions.ConnectionError("offline")
            if failure == "invalid_url":
                raise requests.exceptions.MissingSchema("no scheme")
            response = requests.Response()
            response.status_code = 200
            response.raw = io.BytesIO(b">sp|P1|A\nPEPTIDE\n")
            return response

        monkeypatch.setattr(requests, "get", fake_get)
        if failure == "save":
            monkeypatch.setattr(os, "replace", fail)
        presenter.view.add_contaminants_button.click()

        assert len(shown_errors) == 1
        assert expected_fragment in shown_errors[0].lower()

    @pytest.mark.parametrize(
        "button_name", ["combine_fasta_button", "combine_fragpipe_fasta_button"]
    )
    def test_combine_with_nothing_ticked_asks_without_save_dialog(
        self,
        presenter: FastaManagerPresenter,
        monkeypatch: pytest.MonkeyPatch,
        button_name: str,
    ):
        shown_info: list[str] = []
        monkeypatch.setattr(presenter.view, "show_info", shown_info.append)
        getattr(presenter.view, button_name).click()
        assert len(shown_info) == 1
        assert "tick" in shown_info[0].lower()

    def test_combine_reports_dropped_duplicates_and_expected_errors(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        shown_errors: list[str],
        caplog: pytest.LogCaptureFixture,
    ):
        project = create_project(tmp_path / "P1", "a.fasta", "b.fasta")
        presenter.update_project_path(project)
        shown_info: list[str] = []
        monkeypatch.setattr(presenter.view, "show_info", shown_info.append)

        with caplog.at_level(logging.INFO):
            presenter.view.combine_fasta.emit("out.fasta")
        assert len(shown_info) == 1
        assert "1" in shown_info[0]
        assert "Dropped 1 identical duplicate" in caplog.text
        assert shown_errors == []

        (project / "data" / "fasta" / "b.fasta").unlink()
        presenter.view.combine_fasta.emit("out.fasta")
        assert len(shown_errors) == 1
        assert "b.fasta" in shown_errors[0]
        assert len(shown_info) == 1

    def test_scan_keeps_tick_marks_and_ticks_new_files_without_decoys(
        self, presenter: FastaManagerPresenter, tmp_path: pathlib.Path
    ):
        project = create_project(tmp_path / "P1", "a.fasta", "b.fasta")
        presenter.update_project_path(project)
        untick(presenter, "a.fasta")
        fasta_directory = project / "data" / "fasta"
        for name, content in {
            "new.fasta": ">sp|P2|B\nMSEQ\n",
            "decoys.fasta": ">sp|P2|B\nMSEQ\n>rev_sp|P2|B\nQESM\n",
            "invalid.fasta": "no header\n",
        }.items():
            (fasta_directory / name).write_text(content, encoding="utf-8")

        presenter.view.destination_scan_button.click()

        assert presenter.view.get_tick_marks() == {
            "a.fasta": False,
            "b.fasta": True,
            "new.fasta": True,
            "decoys.fasta": False,
            "invalid.fasta": True,
        }

    def test_loading_another_project_does_not_inherit_tick_marks(
        self, presenter: FastaManagerPresenter, tmp_path: pathlib.Path
    ):
        presenter.update_project_path(create_project(tmp_path / "P1", "a.fasta"))
        untick(presenter, "a.fasta")
        presenter.update_project_path(create_project(tmp_path / "P2", "a.fasta"))
        assert presenter.view.get_selected_files() == ["a.fasta"]

    @pytest.mark.parametrize(
        ("combined_name", "loaded_path"),
        [("new.fasta", "P1"), ("b.fasta", "P1"), ("b.fasta", "P1/../P1")],
    )
    def test_created_or_replaced_combined_file_is_listed_but_not_ticked(
        self,
        presenter: FastaManagerPresenter,
        tmp_path: pathlib.Path,
        combined_name: str,
        loaded_path: str,
    ):
        project = create_project(tmp_path / "P1", "a.fasta", "b.fasta", "c.fasta")
        presenter.update_project_path(tmp_path / loaded_path)
        untick(presenter, "c.fasta")

        combined_path = project / "data" / "fasta" / combined_name
        presenter.view.combine_fasta.emit(combined_path.as_posix())

        expected = {"a.fasta": True, "b.fasta": True, "c.fasta": False}
        assert presenter.view.get_tick_marks() == expected | {combined_name: False}

    def test_combined_file_in_another_folder_does_not_change_tick_marks(
        self, presenter: FastaManagerPresenter, tmp_path: pathlib.Path
    ):
        presenter.update_project_path(create_project(tmp_path / "P1", "a.fasta"))
        presenter.view.combine_fasta.emit((tmp_path / "a.fasta").as_posix())
        assert presenter.view.get_selected_files() == ["a.fasta"]
