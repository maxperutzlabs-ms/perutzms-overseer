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
            table = create_metadata_table(
                [rawfile], RawfileAnalyzerSettings().regex_percentage_pattern
            )
        assert table["Filename"].tolist() == [filename]
        assert table["Run number"].tolist() == [expected_run_number]
        assert caplog.records == []

    def test_uses_filename_run_numbers_when_all_files_have_one(
        self, tmp_path: pathlib.Path
    ):
        first = _create_rawfile(tmp_path, "20260101_timsHT_b_10.d", 1_700_000_000)
        second = _create_rawfile(tmp_path, "20260101_timsHT_a_2.d", 1_700_000_100)
        table = create_metadata_table(
            [first, second], RawfileAnalyzerSettings().regex_percentage_pattern
        )
        assert table["Filename"].tolist() == [second.name, first.name]
        assert table["Run number"].tolist() == [2, 10]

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
            table = create_metadata_table(
                [tims, other], RawfileAnalyzerSettings().regex_percentage_pattern
            )
        assert table["Filename"].tolist() == [other.name, tims.name]
        assert table["Run number"].tolist() == [1, 2]
        assert caplog.records == []


@pytest.mark.unit
class TestRawfileAnalyzerModel:
    def test_initializes_regex_percentage_pattern_from_settings(self):
        model = RawfileAnalyzerModel()
        assert model.regex_percentage_pattern == model.settings.regex_percentage_pattern
