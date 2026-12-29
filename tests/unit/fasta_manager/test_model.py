from __future__ import annotations

import pathlib

import profasta
import pytest

from perutzms_overseer.apps.fasta_manager.model import FastaManagerModel

ENTRY_1 = ">sp|P1|A\nPEPTIDE\n"
ENTRY_2 = ">sp|P2|B\nMSEQ\n"


@pytest.fixture
def model(tmp_path: pathlib.Path) -> FastaManagerModel:
    """A model with the files `a.fasta` and `b.fasta` in its destination."""
    (tmp_path / "a.fasta").write_text(ENTRY_1, encoding="utf-8")
    (tmp_path / "b.fasta").write_text(ENTRY_2, encoding="utf-8")
    model = FastaManagerModel()
    model.set_destination_directory(tmp_path)
    model.update_fasta_files_in_destination()
    return model


@pytest.mark.unit
class TestCombineFasta:
    def test_output_can_replace_one_of_its_inputs(
        self, model: FastaManagerModel, tmp_path: pathlib.Path
    ):
        model.combine_fasta(["a.fasta", "b.fasta"], "a.fasta", add_decoy=False)
        combined = list(profasta.io.parse_fasta(tmp_path / "a.fasta"))
        assert [entry.sequence for entry in combined] == ["PEPTIDE", "MSEQ"]

    def test_error_while_writing_keeps_the_old_file(
        self,
        model: FastaManagerModel,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        def fail(*args: object, **kwargs: object) -> None:
            raise OSError("disk full")

        monkeypatch.setattr(profasta.decoy, "write_decoy_fasta", fail)
        with pytest.raises(OSError, match="disk full"):
            model.combine_fasta(["a.fasta", "b.fasta"], "a.fasta", add_decoy=True)

        assert (tmp_path / "a.fasta").read_text(encoding="utf-8") == ENTRY_1
        assert {path.name for path in tmp_path.iterdir()} == {"a.fasta", "b.fasta"}
