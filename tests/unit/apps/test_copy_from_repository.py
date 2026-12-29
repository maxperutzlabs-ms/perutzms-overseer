from __future__ import annotations

import pathlib

import pytest
from PySide6.QtWidgets import QApplication, QFileDialog

from perutzms_overseer.apps.fasta_manager.presenter import FastaManagerPresenter
from perutzms_overseer.apps.notebook_manager.presenter import NotebookManagerPresenter

type Presenter = FastaManagerPresenter | NotebookManagerPresenter


class CopySetup:
    """A tool with a destination, whose file dialog returns `selected_files`."""

    def __init__(
        self,
        presenter: Presenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        self.presenter = presenter
        self.repository = tmp_path / "repository"
        self.destination = tmp_path / "destination"
        self.selected_files: list[str] = []
        self.messages: list[str] = []
        self.repository.mkdir()
        self.destination.mkdir()
        monkeypatch.setattr(presenter.view, "show_error", self.messages.append)
        monkeypatch.setattr(presenter.view, "show_info", self.messages.append)
        monkeypatch.setattr(
            QFileDialog, "getOpenFileNames", lambda *args: (self.selected_files, "")
        )
        presenter.update_project_path(self.destination)

    def copy(self, *names: str) -> None:
        self.selected_files = [str(self.repository / name) for name in names]
        self.presenter.view.add_from_repository_button.click()


@pytest.fixture(params=[FastaManagerPresenter, NotebookManagerPresenter])
def setup(
    request: pytest.FixtureRequest,
    qapp: QApplication,
    tmp_path: pathlib.Path,
    monkeypatch: pytest.MonkeyPatch,
) -> CopySetup:
    return CopySetup(request.param(), tmp_path, monkeypatch)


@pytest.mark.unit
class TestCopyFilesFromRepository:
    def test_missing_and_existing_files_do_not_stop_the_others_and_give_one_message(
        self, setup: CopySetup
    ):
        for name in ["existing.fasta", "good.fasta"]:
            (setup.repository / name).write_text(">sp|P1|A\nNEW\n")
        (setup.destination / "existing.fasta").write_text(">sp|P1|A\nOLD\n")

        setup.copy("missing.fasta", "existing.fasta", "good.fasta")

        assert (setup.destination / "good.fasta").read_text() == ">sp|P1|A\nNEW\n"
        assert (setup.destination / "existing.fasta").read_text() == ">sp|P1|A\nOLD\n"
        assert len(setup.messages) == 1
        copied, not_copied = setup.messages[0].split("Not copied:")
        assert "good.fasta" in copied
        assert "missing.fasta" in not_copied and "existing.fasta" in not_copied

    def test_only_the_notebook_manager_reports_a_complete_copy(self, setup: CopySetup):
        (setup.repository / "good.fasta").write_text(">sp|P1|A\nPEPTIDE\n")
        setup.copy("good.fasta")
        if isinstance(setup.presenter, FastaManagerPresenter):
            assert setup.messages == []
            assert setup.presenter.view.get_selected_files() == ["good.fasta"]
        else:
            assert len(setup.messages) == 1
            assert "good.fasta" in setup.messages[0]
            assert "Not copied:" not in setup.messages[0]

    def test_cancelled_file_dialog_does_nothing(self, setup: CopySetup):
        setup.copy()
        assert setup.messages == []
