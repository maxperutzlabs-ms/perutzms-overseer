import pathlib
from typing import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLineEdit


class DropPathEdit(QLineEdit):
    """Custom QLineEdit that validates paths and accepts drag & drop.

    Attributes:
        validate_path: Function that validates paths.
        path_changed: Signal emitted when a path has been dropped and accepted.
    """

    validate_path: Callable[[str], bool]
    path_changed = Signal(pathlib.Path)

    def __init__(self, accept_file: bool, accept_folder: bool):
        super().__init__()
        self.setAcceptDrops(True)
        self.validate_path = self._create_path_validator(accept_file, accept_folder)

    def dragEnterEvent(self, event):
        """Accept drag events only for folders."""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if len(urls) == 1 and self.validate_path(urls[0].toLocalFile()):
                event.acceptProposedAction()

    def dropEvent(self, event):
        """Handle file or folder drop."""
        urls = event.mimeData().urls()
        dropped_path = pathlib.Path(urls[0].toLocalFile())
        if dropped_path.as_posix() == self.text():
            return

        self.setText(dropped_path.as_posix())
        self.path_changed.emit(dropped_path)

    def _create_path_validator(
        self, accept_file: bool, accept_folder: bool
    ) -> Callable[[str], bool]:
        """Create a path validator function.

        Args:
            accept_file: Whether to accept files.
            accept_folder: Whether to accept folders.

        Returns:
            A function that validates paths.
        """

        def _validate_path(path: str) -> bool:
            path_obj = pathlib.Path(path)
            if not path_obj.exists():
                return False
            if accept_file and path_obj.is_file():
                return True
            if accept_folder and path_obj.is_dir():
                return True
            return False

        return _validate_path
