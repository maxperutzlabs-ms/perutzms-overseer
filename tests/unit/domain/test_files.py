from __future__ import annotations

import os
import pathlib

import pytest

from perutzms_overseer.domain.files import write_and_replace


@pytest.mark.unit
class TestWriteAndReplace:
    def test_replaces_an_existing_file_through_a_temporary_file_in_its_folder(
        self, tmp_path: pathlib.Path
    ):
        path = tmp_path / "a.fasta"
        path.write_text("old")
        with write_and_replace(path) as temporary_path:
            assert temporary_path.parent == tmp_path
            assert temporary_path.suffix == ".tmp"
            temporary_path.write_text("new")
        assert path.read_text() == "new"
        assert list(tmp_path.iterdir()) == [path]

    @pytest.mark.parametrize("fails_at", ["write", "replace"])
    def test_error_keeps_the_old_file_and_leaves_no_temporary_file(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, fails_at: str
    ):
        def fail(*args: object) -> None:
            raise PermissionError("access denied")

        path = tmp_path / "a.fasta"
        path.write_text("old")
        if fails_at == "replace":
            monkeypatch.setattr(os, "replace", fail)

        with pytest.raises(PermissionError):
            with write_and_replace(path) as temporary_path:
                temporary_path.write_text("ne")
                if fails_at == "write":
                    fail()

        assert path.read_text() == "old"
        assert list(tmp_path.iterdir()) == [path]
