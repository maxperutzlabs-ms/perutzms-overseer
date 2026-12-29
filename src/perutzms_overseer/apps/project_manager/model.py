import logging
import os
import pathlib

logger = logging.getLogger(__name__)

PROJECT_SKELETON = {
    "data": ["raw", "processed", "post_processed", "fasta", "external"],
    "notebooks": [],
    "references": [],
    "reports": [],
    "src": [],
}


def create_project_skeleton(root: pathlib.Path, skeleton: dict[str, list[str]]):
    logger.info(f"Attempting to create project skeleton at {root}")
    if not root.is_absolute():
        raise ValueError(
            f"The project path {root.as_posix()!r} is relative. "
            "Provide a full path, for example 'D:/projects/my_project'."
        )
    parent_dir = root.parent
    if not parent_dir.exists():
        logger.error(
            f"Failed to create project: Parent directory {parent_dir} not found. "
            "Please check if the path exists."
        )
        raise FileNotFoundError(
            f"Project parent directory does not exist: {parent_dir}"
        )
    if not os.access(parent_dir, os.W_OK):
        logger.error(
            f"Permission denied: Cannot write to {parent_dir}. "
            f"Current permissions: {oct(os.stat(parent_dir).st_mode)[-3:]}"
        )
        raise PermissionError(
            f"Cannot create project: No write access to directory {parent_dir}"
        )
    if root.exists() and not os.access(root, os.W_OK):
        logger.error(
            f"Permission denied: Cannot write to {root}. "
            f"Current permissions: {oct(os.stat(root).st_mode)[-3:]}"
        )
        raise PermissionError(
            f"Cannot create project: No write access to directory {root}"
        )

    if not root.exists():
        logger.info("Creating project directory root folder")
        root.mkdir(parents=True)

    for folder, subfolders in skeleton.items():
        folder_path = root / folder
        folder_path.mkdir(exist_ok=True)
        logger.info(f"Creating folder: {folder}")
        for subfolder in subfolders:
            subfolder_path = folder_path / subfolder
            subfolder_path.mkdir(exist_ok=True)
            logger.info(f"Creating folder: {folder} / {subfolder}")


class ProjectManagerModel:
    """Model for the ProjectManagerPresenter."""

    project_path: pathlib.Path | None
    project_skeleton: dict[str, list[str]]

    def __init__(self):
        self.project_path = None
        self.project_skeleton = PROJECT_SKELETON

    def create_project(self):
        """Create a project skeleton."""
        if self.project_path is None:
            raise ValueError("Project path not set")
        create_project_skeleton(self.project_path, self.project_skeleton)
