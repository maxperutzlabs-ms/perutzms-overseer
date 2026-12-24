from __future__ import annotations

import logging
import pathlib

import pytest

from perutzms_overseer import config
from perutzms_overseer.config import UserConfigError, load_user_config


@pytest.fixture
def config_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    path = tmp_path / "config.yaml"
    monkeypatch.setattr(config, "get_config_path", lambda: path)
    return path


@pytest.mark.unit
class TestLoadUserConfig:
    @pytest.mark.parametrize(
        ("content", "expected_line"),
        [
            (b'fasta_manager:\n  repository_path: "\\\\server\\share"\n', "line 2"),
            ("fasta_manager:\n  repository_path: Bücher\n".encode("cp1252"), "line 2"),
            (b"fasta_manager:\n  repository_path: 2026-13-45\n", ""),
            (b"- fasta_manager\n", ""),
        ],
        ids=["yaml-error", "not-utf8", "impossible-date", "not-a-mapping"],
    )
    def test_faulty_file_is_reported_and_not_changed(
        self, config_path: pathlib.Path, content: bytes, expected_line: str
    ):
        config_path.write_bytes(content)
        with pytest.raises(UserConfigError) as error_info:
            load_user_config()
        assert str(config_path) in str(error_info.value)
        assert expected_line in str(error_info.value)
        assert config_path.read_bytes() == content

    def test_unreadable_file_is_reported(self, config_path: pathlib.Path):
        config_path.mkdir()
        with pytest.raises(UserConfigError):
            load_user_config()

    def test_invalid_sections_are_ignored_with_a_warning(
        self, config_path: pathlib.Path, caplog: pytest.LogCaptureFixture
    ):
        config_path.write_text(
            "fasta_manager:\nnotebook_manager: text\nfasta_manger: {}\n"
            "rawfile_analyzer:\n  metadata_table_name: a.tsv\n",
            encoding="utf-8",
        )
        with caplog.at_level(logging.WARNING):
            settings = load_user_config()
        assert settings == {
            "fasta_manager": {},
            "rawfile_analyzer": {"metadata_table_name": "a.tsv"},
        }
        assert len(caplog.records) == 2
        assert "'notebook_manager'" in caplog.text
        assert "'fasta_manger'" in caplog.text
