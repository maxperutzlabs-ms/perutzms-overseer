import pathlib

import pytest

from perutzms_overseer.apps.project_archivist.model import _select_files_from_project
from perutzms_overseer.apps.project_archivist.settings import ProjectArchivistSettings


@pytest.mark.unit
class TestSelectFilesFromProject:
    @pytest.mark.parametrize(
        "relative_path",
        ["data/raw/run1.htrms", "data/raw/RUN1.HTRMS", "data/raw/run1.raw"],
    )
    def test_default_exclusions_skip_raw_data_files(
        self, tmp_path: pathlib.Path, relative_path: str
    ):
        project_path = tmp_path / "project"
        kept_file = project_path / "data" / "processed" / "table.tsv"
        excluded_file = project_path / relative_path
        for file_path in (kept_file, excluded_file):
            file_path.parent.mkdir(parents=True, exist_ok=True)
            file_path.write_bytes(b"x")

        exclusion_patterns = ProjectArchivistSettings().exclusion_patterns_archive
        selected = _select_files_from_project(project_path, exclusion_patterns)

        assert kept_file in selected
        assert excluded_file not in selected
