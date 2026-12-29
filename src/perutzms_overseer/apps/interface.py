import pathlib
from abc import ABC, abstractmethod
from typing import Protocol, Self

from PySide6.QtWidgets import QWidget


class AppSettingsInterface(Protocol):
    @classmethod
    def from_dict(cls, data: dict) -> Self: ...
    def update_from_dict(self, data: dict) -> None: ...


class AppPresenterInterface[ViewT: QWidget](ABC):
    view: ViewT

    @abstractmethod
    def apply_settings(self, settings: dict):
        pass

    @abstractmethod
    def update_project_path(self, path: pathlib.Path):
        pass

    def get_project_subfolder(self) -> str | None:
        """Return the project subfolder that the app uses, relative to the project.

        None (default) means that the app does not use a subfolder.
        """
        return None

    def confirm_close(self) -> bool:
        """Return True if the main window may close.

        An app with a running task asks the user, and cancels the task if they agree.
        """
        return True
