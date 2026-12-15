import logging
from dataclasses import dataclass

logger = logging.getLogger(__name__)


@dataclass
class NotebookManagerSettings:
    notebook_subdirectory: str = "notebooks"
    repository_path: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> "NotebookManagerSettings":
        instance = cls()
        instance.update_from_dict(data)
        return instance

    def update_from_dict(self, data: dict) -> None:
        _str_fields = {"notebook_subdirectory"}
        _optional_str_fields = {"repository_path"}
        for key, value in data.items():
            if key in _str_fields:
                if not isinstance(value, str):
                    logger.warning(
                        "NotebookManagerSettings: %r expected str, got %s - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                setattr(self, key, value)
            elif key in _optional_str_fields:
                if value is not None and not isinstance(value, str):
                    logger.warning(
                        "NotebookManagerSettings: %r expected str or null, got %s"
                        " - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                setattr(self, key, value)
            else:
                logger.warning(
                    "NotebookManagerSettings: unknown key %r - ignoring.", key
                )
