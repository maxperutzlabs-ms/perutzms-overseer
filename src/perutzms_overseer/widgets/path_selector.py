import importlib.resources as pkg_resources
import os
import pathlib

from PySide6.QtCore import QSize, Signal
from PySide6.QtGui import QIcon
from PySide6.QtWidgets import (
    QFileDialog,
    QHBoxLayout,
    QMessageBox,
    QPushButton,
    QWidget,
)

from perutzms_overseer.resources import icons
from perutzms_overseer.widgets.utils import create_colored_pixmap
from perutzms_overseer.widgets.widgets import DropPathEdit, IconPushButton


class PathSelectionWidget(QWidget):
    """Widget for selecting files or folders with drag & drop support.

    This widget allows the user to select a file or folder using a file dialog, enter a
    path manually, or drag and drop a file or folder into the line edit. This widget
    contains a button to open a file dialog, a line edit for displaying and editing the
    path, and a button to reveal the path in the file explorer.

    Signals:
        path_changed: Emitted when a valid path is selected or entered.
        path_cleared: Emitted when the path is cleared.
    """

    path_changed = Signal(pathlib.Path)
    path_cleared = Signal()

    _active_path: pathlib.Path | None
    _browser_default_path: str
    _reveal_icon_path: str

    def __init__(
        self,
        accept_file: bool = False,
        accept_folder: bool = False,
        require_path_exists: bool = False,
        allow_editing: bool = True,
        allow_drag_drop: bool = True,
        button_text: str = "Browse",
        button_tooltip: str = "",
        placeholder_text: str = "Select path ...",
        use_default_layout: bool = True,
    ):
        """Initialize the widget.

        The widget must bet set to either accept files or folders, but not both at the
        same time.

        Args:
            accept_file: Whether to accept files in selection dialog.
            accept_folder: Whether to accept folders in selection dialog.
            require_path_exists: Whether the path must exist to be accepted.
            allow_editing: Whether to allow manual editing of the path.
            allow_drag_drop: Whether to allow drag & drop of paths.
            button_text: Text to display on the browse button.
            button_tooltip: Tooltip of the browse button. Empty for no tooltip.
            placeholder_text: Placeholder text for the line edit.
            use_default_layout: Whether to use the default horizontal layout. If True,
                the button and text edit widgets are added to a horizontal layout and
                added to the layout of the PathSelectionWidget. If False, the user must
                add the widgets manually to a layout in order to display them. The
                widgets should be accessed using the get_widgets() method.
        """
        if not accept_file and not accept_folder:
            raise ValueError("Must accept either files or folders.")
        if accept_file and accept_folder:
            raise ValueError("Cannot accept both files and folders at the same time.")

        super().__init__()

        self.accept_file = accept_file
        self.accept_folder = accept_folder
        self.require_path_exists = require_path_exists

        self._active_path = None
        self._browser_default_path = pathlib.Path().home().as_posix()
        self._reveal_icon_path = str(
            pkg_resources.files(icons) / "reveal-in-explorer_24x24.png"
        )

        self._setup_ui(
            button_text,
            button_tooltip,
            placeholder_text,
            allow_editing,
            allow_drag_drop,
        )
        self._setup_connections()
        if use_default_layout:
            self._apply_default_layout()

    def set_path(self, path: pathlib.Path | None):
        """Set the path programmatically.

        Args:
            path: If the path is not None, it will be set in the line edit and the
                reveal button will be enabled. The path_changed signal will be emitted.
                If it is None, the line edit will be cleared and the reveal button will
                be disabled, and the path_cleared signal will be emitted.
        """
        if path is None:
            self._clear_active_path()
            return

        self._set_active_path(path)

    def get_path(self) -> pathlib.Path | None:
        """Get the currently selected path."""
        return self._active_path

    def set_browser_default_path(self, path: pathlib.Path):
        """Set the default path for the file dialog."""
        if path.exists() and path.is_dir():
            self._browser_default_path = path.as_posix()
        if path.exists() and path.is_file():
            self._browser_default_path = path.parent.as_posix()

    def get_widgets(self) -> tuple[QPushButton, DropPathEdit, IconPushButton]:
        """Get the path selector widgets."""
        return self.browse_button, self.path_edit, self.reveal_button

    def _setup_ui(
        self,
        button_text: str,
        button_tooltip: str,
        placeholder_text: str,
        allow_editing: bool,
        allow_drag_drop: bool,
    ):
        """Set up the user interface."""
        self.browse_button = QPushButton(button_text)
        self.browse_button.setToolTip(button_tooltip)

        self.path_edit = DropPathEdit(
            accept_file=self.accept_file,
            accept_folder=self.accept_folder,
            accept_drag_drop=allow_drag_drop,
        )
        self.path_edit.setPlaceholderText(placeholder_text)
        self.path_edit.setReadOnly(not allow_editing)

        self.reveal_button = self._create_reveal_button()
        self.reveal_button.setToolTip("Reveal path in file explorer.")
        self.reveal_button.setEnabled(False)

    def _apply_default_layout(self):
        """Apply the default horizontal layout to the widget."""
        layout = QHBoxLayout()
        layout.setContentsMargins(0, 0, 0, 0)
        layout.addWidget(self.browse_button)
        layout.addWidget(self.path_edit, 1)
        layout.addWidget(self.reveal_button)
        self.setLayout(layout)

    def _create_reveal_button(self, *args, **kwargs) -> IconPushButton:
        """Create the reveal button with a custom icon."""
        reveal_button = IconPushButton(*args, **kwargs)

        reveal_pixmap_dark_grey = create_colored_pixmap(
            self._reveal_icon_path, (90, 90, 90)
        )
        reveal_pixmap_light_grey = create_colored_pixmap(
            self._reveal_icon_path, (220, 220, 220)
        )
        reveal_pixmap_white = create_colored_pixmap(
            self._reveal_icon_path, (255, 255, 255)
        )

        reveal_in_explorer_icon = QIcon()
        reveal_in_explorer_icon.addPixmap(reveal_pixmap_dark_grey, QIcon.Mode.Normal)
        reveal_in_explorer_icon.addPixmap(reveal_pixmap_light_grey, QIcon.Mode.Disabled)
        reveal_in_explorer_icon.addPixmap(reveal_pixmap_white, QIcon.Mode.Active)

        reveal_button.setIcon(reveal_in_explorer_icon)
        reveal_button.setIconSize(QSize(24, 24))
        return reveal_button

    def _setup_connections(self):
        """Set up signal connections."""
        self.browse_button.clicked.connect(self._browse_path)
        self.path_edit.path_changed.connect(self._set_active_path)
        self.path_edit.editingFinished.connect(self._on_path_manually_edited)
        self.reveal_button.clicked.connect(self._reveal_in_explorer)

    def _browse_path(self):
        """Open file dialog to browse for a path."""
        if self._active_path is None:
            dialog_dir = self._browser_default_path
        else:
            dialog_dir = self._active_path.as_posix()

        if not self.accept_file and not self.accept_folder:
            raise ValueError("Must accept either files or folders.")
        elif self.accept_file:
            path, _ = QFileDialog.getOpenFileName(self, "Select File", dialog_dir)
        else:
            path = QFileDialog.getExistingDirectory(self, "Select Folder", dialog_dir)

        if path:
            self._set_active_path(pathlib.Path(path))

    def _on_path_manually_edited(self):
        """Handle manual editing of the path."""
        path_text = self.path_edit.text().strip()
        if len(path_text) >= 2 and path_text[0] == path_text[-1] == '"':
            path_text = path_text[1:-1]
        path = pathlib.Path(path_text)

        # If it doesn't matter if the path exists or not, set the active path directly
        if not self.require_path_exists:
            if not path_text:
                self._clear_active_path()
            else:
                self._set_active_path(path)
            return

        if not path_text:
            self._restore_active_path()
            return

        # Check if the path exists and is valid
        reason = None
        if not os.path.exists(path_text):
            reason = (
                f"The path {path.as_posix()!r} does not exist or cannot be reached. "
                "Check the spelling or use the button to select it."
            )
        elif self.accept_file and not path.is_file():
            reason = (
                f"The path {path.as_posix()!r} is not a file. Please select a file."
            )
        elif self.accept_folder and not path.is_dir():
            reason = (
                f"The path {path.as_posix()!r} is not a folder. Please select a folder."
            )

        if reason is None:
            self._set_active_path(path)
            return

        is_edited = self._active_path is None or path != self._active_path
        # Restore the text before opening the dialog, because losing focus can emit
        # editingFinished again.
        self._restore_active_path()
        if is_edited:
            QMessageBox.warning(self.path_edit.window(), "Invalid path", reason)

    def _restore_active_path(self):
        """Reset the text field and reveal button to the active path."""
        if self._active_path is None:
            self._clear_active_path()
        else:
            self._set_active_path(self._active_path)

    def _clear_active_path(self):
        """If an active path is set, clear the path and emit the path_cleared signal."""
        if self._active_path is not None:
            self.path_cleared.emit()
        self._active_path = None
        self.path_edit.clear()
        self.reveal_button.setEnabled(False)

    def _set_active_path(self, path: pathlib.Path):
        """Set the active path and emit the path_changed signal."""
        if self._active_path is None or self._active_path != path:
            self._active_path = path
            self.path_changed.emit(path)
        self.path_edit.setText(self._active_path.as_posix())
        self.reveal_button.setEnabled(path.exists())

    def _reveal_in_explorer(self):
        """Reveal the path in the file explorer."""
        if self._active_path is None:
            return

        # In case the path has been deleted externally
        if not self._active_path.exists():
            self.reveal_button.setEnabled(False)
            QMessageBox.warning(
                self.path_edit.window(),
                "Path not found",
                f"Cannot reveal {self._active_path.as_posix()!r} because it no longer "
                "exists or cannot be reached.",
            )
            return

        if self._active_path.is_file():
            directory = self._active_path.parent
        else:
            directory = self._active_path

        if os.name == "nt":  # Windows
            os.startfile(directory)
        else:
            raise NotImplementedError(
                f"Revealing in file explorer is not implemented for this OS {os.name}."
            )


if __name__ == "__main__":
    # Example usage
    import sys

    from PySide6.QtWidgets import QApplication

    app = QApplication(sys.argv)
    path_selector = PathSelectionWidget(
        accept_file=True,
        require_path_exists=True,
        allow_drag_drop=True,
    )
    path_selector.path_cleared.connect(lambda: print(" - Path cleared"))
    path_selector.path_changed.connect(lambda path: print(f" - Path changed: {path}"))
    path_selector.show()
    sys.exit(app.exec())
