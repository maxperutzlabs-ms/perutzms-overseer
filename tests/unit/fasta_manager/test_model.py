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
        with pytest.raises(OSError, match="a\\.fasta"):
            model.combine_fasta(["a.fasta", "b.fasta"], "a.fasta", add_decoy=True)

        assert (tmp_path / "a.fasta").read_text(encoding="utf-8") == ENTRY_1
        assert {path.name for path in tmp_path.iterdir()} == {"a.fasta", "b.fasta"}

    def test_identical_duplicates_are_dropped_and_counted(
        self, model: FastaManagerModel, tmp_path: pathlib.Path
    ):
        (tmp_path / "b.fasta").write_text(ENTRY_1 + ENTRY_2, encoding="utf-8")
        dropped = model.combine_fasta(["a.fasta", "b.fasta"], "out.fasta", False)
        combined = list(profasta.io.parse_fasta(tmp_path / "out.fasta"))
        assert dropped == 1
        assert [entry.header for entry in combined] == ["sp|P1|A", "sp|P2|B"]
        assert [entry.sequence for entry in combined] == ["PEPTIDE", "MSEQ"]

    @pytest.mark.parametrize(
        ("content_a", "content_b", "expected_parts"),
        [
            (
                ">sp|P1|A desc\nPEPTIDE\n",
                ">sp|P1|A desc\nOTHER\n",
                ["sp|P1|A", "sequence", "a.fasta", "b.fasta"],
            ),
            (
                ">sp|P1|A old\nPEPTIDE\n",
                ">sp|P1|A new\nPEPTIDE\n",
                ["sp|P1|A", "header", "a.fasta", "b.fasta"],
            ),
            (
                ">sp|P1|A\nPEPTIDE\n>sp|P1|A\nOTHER\n",
                ENTRY_2,
                ["sp|P1|A", "sequence", "within", "a.fasta"],
            ),
        ],
    )
    def test_conflicting_duplicates_raise_and_keep_existing_output(
        self,
        model: FastaManagerModel,
        tmp_path: pathlib.Path,
        content_a: str,
        content_b: str,
        expected_parts: list[str],
    ):
        (tmp_path / "a.fasta").write_text(content_a, encoding="utf-8")
        (tmp_path / "b.fasta").write_text(content_b, encoding="utf-8")
        output = tmp_path / "out.fasta"
        output.write_text("existing", encoding="utf-8")

        with pytest.raises(ValueError) as exc_info:
            model.combine_fasta(["a.fasta", "b.fasta"], "out.fasta", False)

        message = str(exc_info.value)
        for part in expected_parts:
            assert part in message
        assert output.read_text(encoding="utf-8") == "existing"

    @pytest.mark.parametrize(
        "empty_files", [{"b.fasta": ""}, {"b.fasta": "", "c.fasta": " \n\n"}]
    )
    def test_files_without_entries_raise_and_keep_existing_output(
        self,
        model: FastaManagerModel,
        tmp_path: pathlib.Path,
        empty_files: dict[str, str],
    ):
        for name, content in empty_files.items():
            (tmp_path / name).write_text(content, encoding="utf-8")
        model.update_fasta_files_in_destination()
        output = tmp_path / "out.fasta"
        output.write_text("existing", encoding="utf-8")

        with pytest.raises(ValueError) as exc_info:
            model.combine_fasta(["a.fasta", *empty_files], "out.fasta", False)

        message = str(exc_info.value)
        assert all(name in message for name in empty_files)
        assert "a.fasta" not in message
        assert output.read_text(encoding="utf-8") == "existing"

    def test_decoy_input_refused_with_decoys_and_allowed_without(
        self, model: FastaManagerModel, tmp_path: pathlib.Path
    ):
        (tmp_path / "a.fasta").write_text(">rev_sp|P1|A\nEDITPEP\n", encoding="utf-8")
        output = tmp_path / "out.fasta"
        output.write_text("existing", encoding="utf-8")

        with pytest.raises(ValueError, match="a.fasta"):
            model.combine_fasta(["a.fasta", "b.fasta"], "out.fasta", True)
        assert output.read_text(encoding="utf-8") == "existing"

        dropped = model.combine_fasta(["a.fasta", "b.fasta"], "out.fasta", False)
        assert dropped == 0
        assert output.exists()

    def test_combine_with_no_selected_files_raises(self, model: FastaManagerModel):
        with pytest.raises(ValueError, match="Tick at least one"):
            model.combine_fasta([], "out.fasta", False)
