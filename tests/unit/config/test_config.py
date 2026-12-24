from __future__ import annotations

import logging
import pathlib

import platformdirs
import pytest
import yaml

from perutzms_overseer import config
from perutzms_overseer.config import (
    UserConfigError,
    get_config_path,
    load_user_config,
)


@pytest.fixture
def config_path(
    tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
) -> pathlib.Path:
    path = tmp_path / "config.yaml"
    monkeypatch.setattr(config, "get_config_path", lambda: path)
    return path


@pytest.mark.unit
class TestGetConfigPath:
    @pytest.mark.parametrize("version", ["0.4.0.dev1", "0.4.0"])
    def test_folder_is_named_after_the_minor_version(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch, version: str
    ):
        monkeypatch.setattr(platformdirs, "user_config_path", lambda *args: tmp_path)
        monkeypatch.setattr(config, "__version__", version)
        assert get_config_path() == tmp_path / "0.4" / "config.yaml"


@pytest.mark.unit
class TestLoadUserConfig:
    def test_first_start_writes_the_defaults_with_an_example_of_a_network_path(
        self, config_path: pathlib.Path
    ):
        config_path.parent.rmdir()
        settings = load_user_config()
        assert settings == config._create_default_config()

        comments = [
            line.removeprefix("#").strip()
            for line in config_path.read_text(encoding="utf-8").splitlines()
            if line.startswith("#")
        ]
        example = yaml.safe_load(comments[-1])
        assert example == {"archive_repository": r"\\server\share\folder"}

    def test_existing_file_is_used_and_not_changed(self, config_path: pathlib.Path):
        content = "project_archivist:\n  archive_repository: 'D:\\archive'\n"
        config_path.write_text(content, encoding="utf-8")
        settings = load_user_config()
        assert settings == {"project_archivist": {"archive_repository": r"D:\archive"}}
        assert config_path.read_text(encoding="utf-8") == content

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
