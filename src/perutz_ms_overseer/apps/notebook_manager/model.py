import pathlib
import shutil

from perutz_ms_overseer.apps.notebook_manager.settings import NotebookManagerSettings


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

    def copy_file_from_repository(self, file_path: pathlib.Path):
        """Copy a file from the repository to the destination directory.

        Raises:
            FileExistsError: If the file already exists in the destination directory.
        """
        if self.destination_directory is None:
            return
        copy_file_to = self.destination_directory / file_path.name
        if copy_file_to.exists():
            raise FileExistsError(f"File {copy_file_to} already exists in destination")
        shutil.copy2(file_path, copy_file_to)
