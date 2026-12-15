import pathlib
from collections.abc import Callable

from PySide6.QtCore import Signal
from PySide6.QtWidgets import QLineEdit, QPushButton


class IconPushButton(QPushButton):
    """Custom QPushButton."""

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)


class DropPathEdit(QLineEdit):
    """Custom QLineEdit that accepts drag & drop.

    Must be configured to accept either files or folders, but not both at the same time.

    Args:
        accept_file: Whether to accept files.
        accept_folder: Whether to accept folders.
        accept_drag_drop: Whether to allow drag & drop.

    Attributes:
        path_changed: Signal emitted when a path has been dropped and accepted.

    """

    path_changed = Signal(pathlib.Path)
    _validate_path: Callable[[str], bool]

    def __init__(
        self,
        accept_file: bool,
        accept_folder: bool,
        accept_drag_drop: bool = True,
    ):
        if not accept_file and not accept_folder:
            raise ValueError("Must accept either files or folders.")
        if accept_file and accept_folder:
            raise ValueError("Cannot accept both files and folders at the same time.")
        super().__init__()
        self.setAcceptDrops(accept_drag_drop)
        self._validate_path = self._create_path_validator(accept_file, accept_folder)

    def dragEnterEvent(self, event):
        """Accept drag events only for folders."""
        if event.mimeData().hasUrls():
            urls = event.mimeData().urls()
            if len(urls) == 1 and self._validate_path(urls[0].toLocalFile()):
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

        def _validate_path_function(path: str) -> bool:
            path_obj = pathlib.Path(path)
            if not path_obj.exists():
                return False
            if accept_file and path_obj.is_file():
                return True
            if accept_folder and path_obj.is_dir():
                return True
            return False

        return _validate_path_function
