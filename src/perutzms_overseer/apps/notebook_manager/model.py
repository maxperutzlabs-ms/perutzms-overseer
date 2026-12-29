import pathlib

from perutzms_overseer.apps.notebook_manager.settings import NotebookManagerSettings


class NotebookManagerModel:
    destination_directory: pathlib.Path | None
    notebook_repository: pathlib.Path | None
    root_directory_notebook_subdir: str
    settings: NotebookManagerSettings

    def __init__(self):
        self.destination_directory = None
        self.notebook_repository = None
        self.root_directory_notebook_subdir = ""
        self.settings = NotebookManagerSettings()

    def apply_settings(self, data: dict) -> None:
        self.settings.update_from_dict(data)
        self.root_directory_notebook_subdir = self.settings.notebook_subdirectory
