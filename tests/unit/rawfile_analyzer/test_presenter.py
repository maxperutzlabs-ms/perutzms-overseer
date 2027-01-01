from __future__ import annotations

import pathlib

import pytest

from perutzms_overseer.apps.rawfile_analyzer.presenter import RawfileAnalyzerPresenter


@pytest.fixture
def presenter(qapp) -> RawfileAnalyzerPresenter:
    instance = RawfileAnalyzerPresenter()
    instance.apply_settings({})
    return instance


@pytest.mark.unit
class TestRawfileAnalyzerPresenter:
    @pytest.mark.parametrize("confirmed", [False, True])
    def test_asks_before_overwriting_existing_table(
        self,
        presenter: RawfileAnalyzerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        confirmed: bool,
    ):
        (tmp_path / "sample.raw").write_bytes(b"data")
        table_path = tmp_path / presenter.model.metadata_table_name
        table_path.write_text("old\n", encoding="utf-8")

        prompts: list[str] = []
        infos: list[str] = []
        monkeypatch.setattr(
            presenter.view,
            "confirm_overwrite",
            lambda text: prompts.append(text) or confirmed,
        )
        monkeypatch.setattr(presenter.view, "show_info", infos.append)

        presenter.model.raw_directory = tmp_path
        presenter.view.create_metadata_table_requested.emit()

        assert len(prompts) == 1
        content = table_path.read_text(encoding="utf-8")
        if confirmed:
            assert "sample.raw" in content
            assert len(infos) == 1
        else:
            assert content == "old\n"
            assert infos == []

    def test_reports_skipped_files_as_error_and_writes_readable_ones(
        self,
        presenter: RawfileAnalyzerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        (tmp_path / "good.raw").write_bytes(b"data")
        (tmp_path / "broken.d").mkdir()

        errors: list[str] = []
        monkeypatch.setattr(presenter.view, "show_error", errors.append)

        presenter.model.raw_directory = tmp_path
        presenter.view.create_metadata_table_requested.emit()

        table_path = tmp_path / presenter.model.metadata_table_name
        content = table_path.read_text(encoding="utf-8")
        assert "good.raw" in content
        assert "broken.d" not in content
        assert len(errors) == 1
        assert "broken.d: contains no '.tdf' file" in errors[0]

    def test_does_not_ask_to_overwrite_when_no_file_can_be_read(
        self,
        presenter: RawfileAnalyzerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        (tmp_path / "broken.d").mkdir()
        table_path = tmp_path / presenter.model.metadata_table_name
        table_path.write_text("old\n", encoding="utf-8")

        prompts: list[str] = []
        errors: list[str] = []
        monkeypatch.setattr(
            presenter.view,
            "confirm_overwrite",
            lambda text: prompts.append(text) or True,
        )
        monkeypatch.setattr(presenter.view, "show_error", errors.append)

        presenter.model.raw_directory = tmp_path
        presenter.view.create_metadata_table_requested.emit()

        assert prompts == []
        assert len(errors) == 1
        assert "broken.d: contains no '.tdf' file" in errors[0]
        assert table_path.read_text(encoding="utf-8") == "old\n"

    @pytest.mark.parametrize("pattern", [r"_(\d+p)", r"_(.+)p"])
    def test_shows_error_and_writes_no_table_when_percentage_is_not_a_number(
        self,
        presenter: RawfileAnalyzerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
        pattern: str,
    ):
        (tmp_path / "QE_20260101_50p.raw").write_bytes(b"data")
        presenter.apply_settings({"regex_percentage_pattern": pattern})

        errors: list[str] = []
        monkeypatch.setattr(presenter.view, "show_error", errors.append)

        presenter.model.raw_directory = tmp_path
        presenter.view.create_metadata_table_requested.emit()

        assert len(errors) == 1
        for part in ("regex_percentage_pattern", pattern, "QE_20260101_50p.raw"):
            assert part in errors[0]
        assert not (tmp_path / presenter.model.metadata_table_name).exists()

    def test_keeps_existing_table_and_shows_error_on_permission_error(
        self,
        presenter: RawfileAnalyzerPresenter,
        tmp_path: pathlib.Path,
        monkeypatch: pytest.MonkeyPatch,
    ):
        (tmp_path / "sample.raw").write_bytes(b"data")
        table_path = tmp_path / presenter.model.metadata_table_name
        table_path.write_text("old\n", encoding="utf-8")

        errors: list[str] = []
        monkeypatch.setattr(presenter.view, "confirm_overwrite", lambda text: True)
        monkeypatch.setattr(presenter.view, "show_error", errors.append)

        def fail_replace(src: object, dst: object) -> None:
            raise PermissionError(13, "Permission denied")

        monkeypatch.setattr("perutzms_overseer.domain.files.os.replace", fail_replace)

        presenter.model.raw_directory = tmp_path
        presenter.view.create_metadata_table_requested.emit()

        assert len(errors) == 1
        assert "Close the file" in errors[0]
        assert "write to this folder" in errors[0]
        assert table_path.read_text(encoding="utf-8") == "old\n"
