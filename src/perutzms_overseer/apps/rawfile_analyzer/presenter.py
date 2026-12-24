import logging
import pathlib

from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.rawfile_analyzer.model import RawfileAnalyzerModel
from perutzms_overseer.apps.rawfile_analyzer.view import RawfileAnalyzerView

logger = logging.getLogger(__name__)


class RawfileAnalyzerPresenter(AppPresenterInterface[RawfileAnalyzerView]):
    model: RawfileAnalyzerModel
    view: RawfileAnalyzerView

    def __init__(self):
        self.model = RawfileAnalyzerModel()
        self.view = RawfileAnalyzerView()
        self._setup_view_connections()

    def apply_settings(self, settings: dict) -> None:
        self.model.apply_settings(settings)

    def update_project_path(self, path: pathlib.Path):
        if not path.is_dir():
            raise FileNotFoundError(f"Project folder not found: {path}")
        _rawfile_directory = path / self.model.root_directory_rawfile_subdir
        if not _rawfile_directory.is_dir():
            _rawfile_directory = path
        self._update_rawfile_dir(_rawfile_directory)

    def _setup_view_connections(self):
        self.view.rawfile_dir_selected.connect(self._update_rawfile_dir)
        self.view.create_metadata_table_requested.connect(self._create_metadata_table)

    def _update_rawfile_dir(self, path: pathlib.Path):
        self.model.raw_directory = path
        self.view.set_rawfile_dir(path)

    def _create_metadata_table(self):
        self.model.scan_directory()
        if not self.model.raw_files:
            logger.warning(
                "No rawfiles found in selected directory: %s", self.model.raw_directory
            )
            self.view.show_info("No rawfiles found in selected directory.")
            return
        self.model.export_metadata()
        logger.info(
            "Metadata table created in rawfile directory: %s", self.model.raw_directory
        )
        self.view.show_info("Metadata table created in rawfile directory.")


if __name__ == "__main__":
    import sys

    from PySide6.QtWidgets import QApplication

    qt_application = QApplication(sys.argv)

    main_app = RawfileAnalyzerPresenter()
    main_app.apply_settings({})
    main_app.view.show()

    qt_application.exec()
