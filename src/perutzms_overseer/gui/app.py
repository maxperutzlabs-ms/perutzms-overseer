import importlib.resources as pkg_resources
import logging
import pathlib
import sys
from collections.abc import Callable

from PySide6.QtCore import QSize, Qt, QThreadPool
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import QApplication, QWidget

import qt_material  # isort:skip

from perutzms_overseer import __version__ as APP_VERSION
from perutzms_overseer.apps.fasta_manager.presenter import FastaManagerPresenter
from perutzms_overseer.apps.interface import AppPresenterInterface
from perutzms_overseer.apps.notebook_manager.presenter import NotebookManagerPresenter
from perutzms_overseer.apps.project_archivist.presenter import (
    ProjectArchivistPresenter,
)
from perutzms_overseer.apps.project_manager.presenter import (
    ProjectLoadStatus,
    ProjectManagerPresenter,
)
from perutzms_overseer.apps.rawfile_analyzer.presenter import RawfileAnalyzerPresenter
from perutzms_overseer.config import (
    UserConfigError,
    get_config_path,
    load_user_config,
    setup_file_logging,
)
from perutzms_overseer.gui.error_reporting import (
    install_excepthook,
    show_startup_warning,
)
from perutzms_overseer.overseer_app.presenter import OverseerPresenter
from perutzms_overseer.resources import icons
from perutzms_overseer.widgets.log_handler import QtLogHandler

LOGGER = logging.getLogger(__name__)

STYLE_SHEET = """
OverseerView {
    background-color: #d0d0d0;
}
AppContainerWidget {
    background-color: #FFFFFF;
    border-radius: 4px;
    padding: 5px;
}
QListWidget {
    background-color: #FFFFFF;
    border-radius: 4px;
    padding: 5px;
}
QListWidget::item {
    border-radius: 4px;
}
QListWidget::item:selected {
    border-radius: 4px;
}
QListWidget::item:hover {
    border-radius: 4px;
}
QPushButton {
    height: 27px;
    text-transform: none;
}
IconPushButton {
    height: 27px;
    min-width: 27px;
    padding-left: 1px;
    padding-right: 1px;
    text-align: center;
}
LogPanel QTextEdit {
    background-color: #FFFFFF;
    border: none;
    border-radius: 4px;
}
"""


PROJECT_MANAGER_APP = ProjectManagerPresenter
APP_TITLE = "PerutzMS Overseer"
APP_ICONs = [
    (str(pkg_resources.files(icons) / "favicon_16.png"), QSize(16, 16)),
    (str(pkg_resources.files(icons) / "favicon_32.png"), QSize(32, 32)),
    (str(pkg_resources.files(icons) / "favicon_64.png"), QSize(64, 64)),
    (str(pkg_resources.files(icons) / "favicon_128.png"), QSize(128, 128)),
]
APP_LIST: dict[str, tuple[type[AppPresenterInterface], str]] = {
    "fasta_manager": (FastaManagerPresenter, "Fasta Manager"),
    "notebook_manager": (NotebookManagerPresenter, "Notebook Manager"),
    "rawfile_analyzer": (RawfileAnalyzerPresenter, "Rawfile Analyzer"),
    "project_archivist": (ProjectArchivistPresenter, "Project Archivist"),
}


def main():
    # Setup logging before anything else logs
    logging.basicConfig(level=logging.DEBUG)
    setup_file_logging()

    main_app = QApplication(sys.argv)
    # style=None keeps the native Windows style; qt-material >= 2.17 sets Fusion
    qt_material.apply_stylesheet(
        main_app, theme="light_blue.xml", style=None, invert_secondary=True
    )
    app_icon = QIcon()
    for icon_path, size in APP_ICONs:
        app_icon.addFile(icon_path, size)

    # Setup style of the overseer app and show the main window
    main_window = OverseerPresenter()
    main_window.view.setWindowTitle(f"{APP_TITLE} - v{APP_VERSION}")
    main_window.view.setWindowIcon(app_icon)
    main_window.view.setAttribute(
        Qt.WidgetAttribute.WA_StyledBackground, True
    )  # Enable stylesheet
    main_window.view.setStyleSheet(STYLE_SHEET)
    main_window.view.show()

    # Wire the Qt log handler to the log panel
    qt_handler = QtLogHandler()
    qt_handler.setLevel(logging.INFO)
    qt_handler.signals.record_received.connect(main_window.view.log_panel.append_record)
    logging.getLogger().addHandler(qt_handler)

    # Report errors from here on, including those raised while loading the settings
    install_excepthook(main_window.view)

    LOGGER.info(f"PerutzMS Overseer v{APP_VERSION} launched.")
    LOGGER.info("Settings file: %s", get_config_path())

    # Load user config (creates appdata dir and default config on first run)
    user_config = _load_settings(main_window.view)

    # Register and setup the project manager and the apps
    registered_apps: dict[str, AppPresenterInterface] = {}
    for app_key, (app_class, display_name) in APP_LIST.items():
        app = app_class()
        main_window.register_app(app, display_name)
        app.apply_settings(user_config.get(app_key, {}))
        registered_apps[display_name] = app

    project_manager = PROJECT_MANAGER_APP()
    project_manager.connect_on_project_loaded(
        _create_project_path_updater(
            registered_apps,
            project_manager.view.show_error,
            project_manager.view.confirm_create_subfolders,
        )
    )
    main_window.register_project_manager(project_manager)

    # Start the event loop.
    main_app.exec()

    # A cancelled task needs a moment to stop, and still uses the log handler
    QThreadPool.globalInstance().waitForDone()


def _load_settings(parent: QWidget) -> dict[str, dict]:
    """Load the user's settings, or warn and use the defaults if the file is faulty."""
    try:
        return load_user_config()
    except UserConfigError as error:
        LOGGER.warning("%s. The default settings are used.", error)
        show_startup_warning(
            parent,
            "Settings not loaded",
            f"{error}.\n\n"
            "The app now starts with the default settings. Your settings file was not"
            " changed. Solve the problem and restart the app to use your settings.\n\n"
            "If the file contains network paths, write them in single quotes, for"
            r" example '\\server\share\folder'.",
        )
        return {}


def _create_project_path_updater(
    apps: dict[str, AppPresenterInterface],
    show_error: Callable[[str], None],
    confirm_create_subfolders: Callable[[str], bool],
) -> Callable[[pathlib.Path], ProjectLoadStatus]:
    """Create a function that updates the project path for all apps.

    If the project lacks subfolders that the apps use, the user is first asked whether
    to create them. An error in one app does not stop the update of the others. All
    errors are logged and shown together at the end.

    TODO: This should be replaced with a signal/event system.

    Args:
        apps: The apps to update, by display name.
        show_error: Function that shows an error message to the user.
        confirm_create_subfolders: Function that shows a question to the user and
            returns True if the missing subfolders should be created.

    Returns:
        A function that returns whether all, some, or no apps were updated.
    """

    def _update_app_project_paths(project_path: pathlib.Path) -> ProjectLoadStatus:
        _offer_missing_subfolders(
            project_path, apps, show_error, confirm_create_subfolders
        )
        failures = []
        for name, app in apps.items():
            try:
                app.update_project_path(project_path)
            except Exception as error:
                LOGGER.error(
                    "%s could not load the project %s: %s",
                    name,
                    project_path,
                    error,
                    exc_info=True,
                )
                failures.append(f"{name}: {str(error) or type(error).__name__}")
        if not failures:
            return ProjectLoadStatus.LOADED
        any_updated = len(failures) < len(apps)
        if any_updated:
            consequence = (
                "These tools may still use the previous project. Check the folders"
                " they show before you use them. All other tools use the new"
                " project."
            )
            status = ProjectLoadStatus.PARTIAL
        else:
            consequence = "The previous project stays active."
            status = ProjectLoadStatus.FAILED
        show_error(
            f"The project {project_path.name!r} could not be loaded in:\n\n"
            + "\n".join(failures)
            + f"\n\n{consequence}"
        )
        return status

    return _update_app_project_paths


def _offer_missing_subfolders(
    project_path: pathlib.Path,
    apps: dict[str, AppPresenterInterface],
    show_error: Callable[[str], None],
    confirm_create_subfolders: Callable[[str], bool],
) -> None:
    """Ask once whether to create the subfolders that the apps use but are missing."""
    if not project_path.is_dir():
        return
    missing: dict[str, list[str]] = {}
    for name, app in apps.items():
        subfolder = app.get_project_subfolder()
        if subfolder is None or (project_path / subfolder).is_dir():
            continue
        # A full path or ".." in the settings can lead out of the project
        if (
            not (project_path / subfolder)
            .resolve()
            .is_relative_to(project_path.resolve())
        ):
            LOGGER.warning(
                "The folder %r in the settings of the %s does not exist and is not"
                " inside the project, so the app does not offer to create it.",
                subfolder,
                name,
            )
            continue
        missing.setdefault(subfolder, []).append(name)
    if not missing:
        return

    folder_list = "\n".join(
        f"{subfolder} ({', '.join(names)})" for subfolder, names in missing.items()
    )
    should_create = confirm_create_subfolders(
        f"The project {project_path.name!r} does not have these folders:\n\n"
        f"{folder_list}\n\n"
        "Create them? Without its folder, a tool uses the project folder instead."
    )
    if not should_create:
        LOGGER.info(
            "Missing subfolders in %s were not created: %s",
            project_path,
            ", ".join(missing),
        )
        return
    # Creating the subfolders would also create a project that was deleted meanwhile
    if not project_path.is_dir():
        return

    created = []
    failures = []
    for subfolder in missing:
        try:
            (project_path / subfolder).mkdir(parents=True, exist_ok=True)
        except OSError as error:
            LOGGER.error(
                "Could not create the missing subfolder %s in %s: %s",
                subfolder,
                project_path,
                error,
            )
            failures.append(f"{subfolder}: {error.strerror or error}")
        else:
            created.append(subfolder)
    if created:
        LOGGER.info(
            "Missing subfolders in %s were created: %s",
            project_path,
            ", ".join(created),
        )
    if failures:
        show_error(
            f"These folders could not be created in the project"
            f" {project_path.name!r}:\n\n"
            + "\n".join(failures)
            + "\n\nThe tools that need them use the project folder instead. Check that"
            " you have permission to create folders there and that no file has the"
            " name of a folder, then load the project again."
        )


if __name__ == "__main__":
    main()
