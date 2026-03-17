from PySide6.QtWidgets import QListWidgetItem

from perutz_ms_overseer.apps.interface import AppPresenterInterface
from perutz_ms_overseer.overseer_app.view import OverseerView


class OverseerPresenter(AppPresenterInterface):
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

    def apply_settings(self): ...

    def update_project_path(self): ...

    def register_app(self, app: AppPresenterInterface, app_name: str):
        """Register an app and add it to the app toolbar."""
        if app_name in self._app_registry:
            raise ValueError(f"App with name '{app_name}' already registered")

        self.view.app_toolbar.addItem(app_name)
        self.view.app_container.addWidget(app.view)
        self._app_registry[app_name] = app
        self._app_name_to_index[app_name] = self._next_app_container_index

        self._next_app_container_index += 1

    def register_project_manager(self, manager_app: AppPresenterInterface):
        self._project_manager = manager_app
        self.view.project_manager_container.addWidget(self._project_manager.view)

    def get_app(self, app_name: str) -> AppPresenterInterface:
        return self._app_registry[app_name]

    def _setup_view_connections(self):
        self.view.app_toolbar.currentItemChanged.connect(self._on_app_selected)

    def _setup_view_attributes(self): ...

    def _on_app_selected(self, item: QListWidgetItem):
        app_index = self._app_name_to_index[item.text()]
        self.view.app_container.setCurrentIndex(app_index)
