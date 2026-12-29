from __future__ import annotations

import os
import pathlib
import shutil

import pytest

from perutzms_overseer.domain.files import copy_files, write_and_replace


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


@pytest.mark.unit
class TestCopyFiles:
    def test_copy_that_fails_halfway_leaves_no_file_and_does_not_stop_the_others(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        def copy_or_fail(source: pathlib.Path, target: pathlib.Path) -> None:
            target.write_text("partial")
            if source.name == "bad.fasta":
                raise OSError("network connection lost")

        monkeypatch.setattr(shutil, "copy2", copy_or_fail)
        repository = tmp_path / "repository"
        destination = tmp_path / "destination"
        repository.mkdir()
        destination.mkdir()
        file_paths = [repository / "bad.fasta", repository / "good.fasta"]
        for file_path in file_paths:
            file_path.write_text("content")

        report = copy_files(file_paths, destination)

        assert report.copied == ["good.fasta"]
        assert report.not_copied == {"bad.fasta": "network connection lost"}
        assert [path.name for path in destination.iterdir()] == ["good.fasta"]
