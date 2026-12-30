import logging
import os

from PySide6.QtWidgets import QListWidgetItem

from perutzms_overseer import config
from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.overseer_app.view import OverseerView

logger = logging.getLogger(__name__)


class OverseerPresenter:
    _active_app: str | None
    _app_registry: dict[str, AppPresenterInterface]
    _app_name_to_index: dict[str, int]
    _next_app_container_index: int
    _project_manager: AppPresenterInterface | None

    def __init__(self):
        self.view: OverseerView = OverseerView()
        # self.model = FastaManagerModel()

        self._next_app_container_index = 0
        self._app_name_to_index = {}
        self._app_registry = {}
        self._active_app = None
        self._project_manager = None

        self._setup_view_connections()
        self._setup_view_attributes()

    def register_app(self, app: AppPresenterInterface, app_name: str):
        """Register an app and add it to the app toolbar.

        The first app is selected, because its view is the one shown at startup.
        """
        if app_name in self._app_registry:
            raise ValueError(f"App with name '{app_name}' already registered")

        self.view.app_toolbar.addItem(app_name)
        self.view.app_container.addWidget(app.view)
        self._app_registry[app_name] = app
        self._app_name_to_index[app_name] = self._next_app_container_index

        self._next_app_container_index += 1
        if self.view.app_toolbar.count() == 1:
            self.view.app_toolbar.setCurrentRow(0)

    def register_project_manager(self, manager_app: AppPresenterInterface):
        self._project_manager = manager_app
        self.view.project_manager_container.addWidget(self._project_manager.view)

    def get_app(self, app_name: str) -> AppPresenterInterface:
        return self._app_registry[app_name]

    def _setup_view_connections(self):
        self.view.confirm_close = self._confirm_close
        self.view.app_toolbar.currentItemChanged.connect(self._on_app_selected)
        self.view.log_panel.open_settings_requested.connect(self._open_settings)
        self.view.log_panel.open_log_folder_requested.connect(self._open_log_folder)

    def _setup_view_attributes(self): ...

    def _on_app_selected(self, item: QListWidgetItem):
        app_index = self._app_name_to_index[item.text()]
        self.view.app_container.setCurrentIndex(app_index)

    def _confirm_close(self) -> bool:
        return all(app.confirm_close() for app in self._app_registry.values())

    def _open_settings(self):
        """Open the settings file, and create it first if it is missing."""
        path = config.get_config_path()
        try:
            config.ensure_user_config()
            # Not the default program, because Windows often has none for YAML files
            os.startfile("notepad.exe", arguments=f'"{path}"')
        except OSError as error:
            logger.error("Could not open the settings file %s: %s", path, error)
            self.view.show_error(
                f"The settings file {path} could not be opened:\n{error}"
            )

    def _open_log_folder(self):
        folder = config.get_log_path().parent
        try:
            os.startfile(folder)
        except OSError as error:
            logger.error("Could not open the log folder %s: %s", folder, error)
            self.view.show_error(
                f"The log folder {folder} could not be opened:\n{error}"
            )
