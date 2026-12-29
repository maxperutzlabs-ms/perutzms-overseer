from __future__ import annotations

import logging

import pytest

from perutzms_overseer.apps.fasta_manager.settings import FastaManagerSettings
from perutzms_overseer.apps.interface import AppSettingsInterface
from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings
from perutzms_overseer.apps.rawfile_analyzer.settings import RawfileAnalyzerSettings


@pytest.mark.unit
class TestUpdateFromDict:
    @pytest.mark.parametrize(
        ("settings_class", "key", "value"),
        [
            (FastaManagerSettings, "regex_pattern", "*.fasta"),
            (RawfileAnalyzerSettings, "regex_percentage_pattern", "(p"),
            (RawfileAnalyzerSettings, "regex_percentage_pattern", r"_\d+p"),
            (
                ProjectArchivistSettings,
                "exclusion_patterns_archive",
                [r"\.tmp$", "*.raw"],
            ),
            (ProjectArchivistSettings, "exclusion_patterns_zip", [r"\.tmp$", "*.sne"]),
        ],
    )
    def test_invalid_regex_gives_a_warning_and_keeps_the_default(
        self,
        settings_class: type[AppSettingsInterface],
        key: str,
        value: str | list[str],
        caplog: pytest.LogCaptureFixture,
    ):
        with caplog.at_level(logging.WARNING):
            settings = settings_class.from_dict({key: value})
        assert getattr(settings, key) == getattr(settings_class(), key)
        assert len(caplog.records) == 1
