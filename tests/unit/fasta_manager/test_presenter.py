from __future__ import annotations

import logging
import pathlib

import profasta
import pytest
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
        assert presenter.view.regex_edit.text() == expected
        assert shown_errors == []

    def test_invalid_regex_is_reported_and_the_last_valid_one_stays(
        self, presenter: FastaManagerPresenter, shown_errors: list[str]
    ):
        presenter.view.regex_edit.setText("*.fasta")
        presenter.view.regex_edit.editingFinished.emit()

        assert len(shown_errors) == 1
        assert "*.fasta" in shown_errors[0]
        assert presenter.model.regex_pattern == DEFAULT_REGEX
        assert presenter.view.regex_edit.text() == DEFAULT_REGEX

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
