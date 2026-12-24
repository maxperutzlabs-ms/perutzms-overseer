from __future__ import annotations

import pytest
from PySide6.QtWidgets import QApplication, QWidget

from perutzms_overseer.gui.app import APP_LIST


@pytest.mark.unit
class TestAppList:
    @pytest.mark.parametrize("app_key", list(APP_LIST))
    def test_presenter_instantiates_with_empty_settings(
        self, qapp: QApplication, app_key: str
    ):
        app_class, _display_name = APP_LIST[app_key]
        presenter = app_class()
        presenter.apply_settings({})
        assert isinstance(presenter.view, QWidget)
