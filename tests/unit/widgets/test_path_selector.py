from __future__ import annotations

import pathlib

import pytest
from PySide6.QtWidgets import QApplication, QMessageBox, QVBoxLayout, QWidget

from perutzms_overseer.widgets.path_selector import PathSelectionWidget


def _record_warnings(
    monkeypatch: pytest.MonkeyPatch,
    widget: PathSelectionWidget,
) -> list[tuple[QWidget | None, str, str, str]]:
    warnings: list[tuple[QWidget | None, str, str, str]] = []

    def fake_warning(
        parent: QWidget | None, title: str, text: str
    ) -> QMessageBox.StandardButton:
        warnings.append((parent, title, text, widget.path_edit.text()))
        return QMessageBox.StandardButton.Ok

    monkeypatch.setattr(QMessageBox, "warning", fake_warning)
    return warnings


@pytest.mark.unit
class TestPathSelectionWidget:
    def test_reveal_deleted_path_warns_and_disables_button(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
    ):
        folder = tmp_path / "project"
        folder.mkdir()
        widget = PathSelectionWidget(accept_folder=True, require_path_exists=True)
        widget.set_path(folder)
        assert widget.reveal_button.isEnabled()

        folder.rmdir()
        warnings = _record_warnings(monkeypatch, widget)
        widget._reveal_in_explorer()

        assert not widget.reveal_button.isEnabled()
        assert len(warnings) == 1
        assert folder.as_posix() in warnings[0][2]

    @pytest.mark.parametrize(
        ("accept_file", "accept_folder", "target_kind", "expected_hint"),
        [
            (False, True, "missing", "does not exist"),
            (False, True, "file", "not a folder"),
            (True, False, "folder", "not a file"),
        ],
        ids=["missing", "file-for-folder", "folder-for-file"],
    )
    def test_invalid_typed_path_restores_before_warning(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
        accept_file: bool,
        accept_folder: bool,
        target_kind: str,
        expected_hint: str,
    ):
        existing = tmp_path / ("existing.txt" if accept_file else "existing")
        if accept_file:
            existing.write_text("x", encoding="utf-8")
        else:
            existing.mkdir()

        if target_kind == "missing":
            invalid = tmp_path / "missing"
        elif target_kind == "file":
            invalid = tmp_path / "wrong.txt"
            invalid.write_text("x", encoding="utf-8")
        else:
            invalid = tmp_path / "wrong_dir"
            invalid.mkdir()

        widget = PathSelectionWidget(
            accept_file=accept_file,
            accept_folder=accept_folder,
            require_path_exists=True,
        )
        widget.set_path(existing)
        warnings = _record_warnings(monkeypatch, widget)

        widget.path_edit.setText(str(invalid))
        widget.path_edit.editingFinished.emit()

        assert widget.get_path() == existing
        assert len(warnings) == 1
        assert expected_hint in warnings[0][2]
        assert invalid.as_posix() in warnings[0][2]
        assert warnings[0][3] == existing.as_posix()

    def test_leaving_deleted_active_path_unchanged_does_not_warn(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
    ):
        folder = tmp_path / "deleted"
        folder.mkdir()
        widget = PathSelectionWidget(accept_folder=True, require_path_exists=True)
        widget.set_path(folder)
        folder.rmdir()
        warnings = _record_warnings(monkeypatch, widget)

        widget.path_edit.editingFinished.emit()

        assert warnings == []
        assert widget.get_path() == folder
        assert not widget.reveal_button.isEnabled()

    def test_clearing_required_path_restores_silently(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
    ):
        folder = tmp_path / "existing"
        folder.mkdir()
        widget = PathSelectionWidget(accept_folder=True, require_path_exists=True)
        widget.set_path(folder)

        widget.path_edit.setText("")
        widget.path_edit.editingFinished.emit()

        assert widget.get_path() == folder
        assert widget.path_edit.text() == folder.as_posix()

    @pytest.mark.parametrize("require_path_exists", [False, True])
    def test_pasted_double_quotes_are_stripped(
        self,
        qapp: QApplication,
        tmp_path: pathlib.Path,
        require_path_exists: bool,
    ):
        folder = tmp_path / "quoted"
        if require_path_exists:
            folder.mkdir()
        widget = PathSelectionWidget(
            accept_folder=True, require_path_exists=require_path_exists
        )

        widget.path_edit.setText(f'"{folder}"')
        widget.path_edit.editingFinished.emit()

        assert widget.get_path() == folder
        assert widget.path_edit.text() == folder.as_posix()

    def test_warning_uses_path_edit_window_when_embedded_without_default_layout(
        self,
        qapp: QApplication,
        monkeypatch: pytest.MonkeyPatch,
        tmp_path: pathlib.Path,
    ):
        widget = PathSelectionWidget(
            accept_folder=True,
            require_path_exists=True,
            use_default_layout=False,
        )
        host = QWidget()
        layout = QVBoxLayout(host)
        for child in widget.get_widgets():
            layout.addWidget(child)

        warnings = _record_warnings(monkeypatch, widget)
        widget.path_edit.setText(str(tmp_path / "missing"))
        widget.path_edit.editingFinished.emit()

        assert len(warnings) == 1
        assert warnings[0][0] is host
