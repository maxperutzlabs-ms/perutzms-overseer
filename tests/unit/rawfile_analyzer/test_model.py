from __future__ import annotations

import logging
import os
import pathlib

import pytest

from perutzms_overseer.apps.rawfile_analyzer.model import (
    RawfileAnalyzerModel,
    create_metadata_table,
)
from perutzms_overseer.apps.rawfile_analyzer.settings import RawfileAnalyzerSettings


def _create_rawfile(
    directory: pathlib.Path, name: str, timestamp: float
) -> pathlib.Path:
    path = directory / name
    if path.suffix.lower() == ".d":
        path.mkdir()
        target = path / "analysis.tdf"
    else:
        target = path
    target.write_bytes(b"data")
    os.utime(target, (timestamp, timestamp))
    return path


@pytest.mark.unit
class TestCreateMetadataTable:
    @pytest.mark.parametrize(
        ("filename", "expected_run_number"),
        [
            ("20260101_timsHT_sample_rerun.d", 1),
            ("20260101_timsHT_sample_12.D", 12),
            ("20260101_timsHT_s.dil_12.d", 12),
            ("20260101_timsHT_sample_12.raw", 12),
        ],
    )
    def test_handles_unusual_tims_ht_names_without_warning(
        self,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
        filename: str,
        expected_run_number: int,
    ):
        rawfile = _create_rawfile(tmp_path, filename, 1_700_000_000)
        with caplog.at_level(logging.WARNING):
            result = create_metadata_table(
                [rawfile], RawfileAnalyzerSettings().regex_percentage_pattern
            )
        assert result.table["Filename"].tolist() == [filename]
        assert result.table["Run number"].tolist() == [expected_run_number]
        assert result.skipped == {}
        assert caplog.records == []

    def test_uses_filename_run_numbers_when_all_files_have_one(
        self, tmp_path: pathlib.Path
    ):
        first = _create_rawfile(tmp_path, "20260101_timsHT_b_10.d", 1_700_000_000)
        second = _create_rawfile(tmp_path, "20260101_timsHT_a_2.d", 1_700_000_100)
        result = create_metadata_table(
            [first, second], RawfileAnalyzerSettings().regex_percentage_pattern
        )
        assert result.table["Filename"].tolist() == [second.name, first.name]
        assert result.table["Run number"].tolist() == [2, 10]

    @pytest.mark.parametrize(
        "other_name",
        ["20260101_thermo_b_1.raw", "20260101_timsHT_a_rerun.d"],
    )
    def test_uses_acquisition_time_order_when_not_all_files_have_a_run_number(
        self, tmp_path: pathlib.Path, caplog: pytest.LogCaptureFixture, other_name: str
    ):
        tims = _create_rawfile(tmp_path, "20260101_timsHT_a_10.d", 1_700_000_100)
        other = _create_rawfile(tmp_path, other_name, 1_700_000_000)
        with caplog.at_level(logging.WARNING):
            result = create_metadata_table(
                [tims, other], RawfileAnalyzerSettings().regex_percentage_pattern
            )
        assert result.table["Filename"].tolist() == [other.name, tims.name]
        assert result.table["Run number"].tolist() == [1, 2]
        assert caplog.records == []

    @pytest.mark.parametrize(
        ("filename", "expected_percentage"),
        [("sample_phospho.raw", None), ("sample_phospho_50p.raw", 50.0)],
    )
    def test_ignores_matches_where_an_optional_group_captures_nothing(
        self, tmp_path: pathlib.Path, filename: str, expected_percentage: float | None
    ):
        rawfile = _create_rawfile(tmp_path, filename, 1_700_000_000)
        result = create_metadata_table([rawfile], r"_(\d+)?p")
        percentages = result.table["Sample amount injected [%]"].tolist()
        assert percentages == [expected_percentage]
        assert result.skipped == {}

    def test_skips_unreadable_files_and_logs_warnings(
        self,
        tmp_path: pathlib.Path,
        caplog: pytest.LogCaptureFixture,
        monkeypatch: pytest.MonkeyPatch,
    ):
        good = _create_rawfile(tmp_path, "good.raw", 1_700_000_000)
        missing_tdf = tmp_path / "broken.d"
        missing_tdf.mkdir()
        raw_dir = tmp_path / "folder.raw"
        raw_dir.mkdir()
        denied = _create_rawfile(tmp_path, "denied.d", 1_700_000_100)

        original_iterdir = pathlib.Path.iterdir

        def fail_on_denied(path: pathlib.Path):
            if path == denied:
                raise PermissionError(13, "Permission denied")
            return original_iterdir(path)

        monkeypatch.setattr(pathlib.Path, "iterdir", fail_on_denied)

        with caplog.at_level(logging.WARNING):
            result = create_metadata_table(
                [good, missing_tdf, raw_dir, denied],
                RawfileAnalyzerSettings().regex_percentage_pattern,
            )

        assert result.table["Filename"].tolist() == [good.name]
        assert result.skipped == {
            missing_tdf.name: "contains no '.tdf' file",
            raw_dir.name: "is a folder, but a Thermo '.raw' must be a file",
            denied.name: "Permission denied",
        }
        assert len(caplog.records) == 3

    def test_skips_d_folder_when_subfolder_size_cannot_be_read(
        self,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        bruker = _create_rawfile(tmp_path, "partial.d", 1_700_000_000)

        def fail_walk(path: pathlib.Path, on_error=None):
            error = PermissionError(13, "Permission denied")
            if on_error is not None:
                on_error(error)
            return iter(())

        monkeypatch.setattr(pathlib.Path, "walk", fail_walk)

        result = create_metadata_table(
            [bruker], RawfileAnalyzerSettings().regex_percentage_pattern
        )
        assert result.table.empty
        assert result.skipped == {bruker.name: "Permission denied"}

    def test_returns_empty_table_when_no_files_are_readable(
        self, tmp_path: pathlib.Path
    ):
        missing_tdf = tmp_path / "broken.d"
        missing_tdf.mkdir()
        result = create_metadata_table(
            [missing_tdf], RawfileAnalyzerSettings().regex_percentage_pattern
        )
        assert result.table.empty
        assert result.skipped == {missing_tdf.name: "contains no '.tdf' file"}


@pytest.mark.unit
class TestRawfileAnalyzerModel:
    def test_initializes_regex_percentage_pattern_from_settings(self):
        model = RawfileAnalyzerModel()
        assert model.regex_percentage_pattern == model.settings.regex_percentage_pattern

    def test_write_metadata_table_wraps_other_os_errors(
        self, tmp_path: pathlib.Path, monkeypatch: pytest.MonkeyPatch
    ):
        model = RawfileAnalyzerModel()
        model.raw_directory = tmp_path
        rawfile = _create_rawfile(tmp_path, "sample.raw", 1_700_000_000)
        table = create_metadata_table([rawfile], model.regex_percentage_pattern).table

        def fail_replace(src: object, dst: object) -> None:
            raise OSError(28, "No space left on device")

        monkeypatch.setattr("perutzms_overseer.domain.files.os.replace", fail_replace)

        with pytest.raises(OSError, match="No space left on device"):
            model.write_metadata_table(table)
