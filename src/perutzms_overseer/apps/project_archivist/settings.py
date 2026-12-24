import logging
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class ProjectArchivistSettings:
    # The exclusion patterns are searched in the path relative to the project folder,
    # for files and folders. Without "^" and "$" they also match longer names, and the
    # archive then lacks unrelated files.
    exclusion_patterns_archive: list[str] = field(
        default_factory=lambda: [
            r"(^|/)\.venv$",
            r"(^|/)\.ipynb_checkpoints$",
            r"^src/\.mypy_cache$",
            r"^src/__pycache__$",
            r"^data/processed/(.*/)?(p0|n0)$",
            r"^data/fasta/.*\.pepindex$",
            r"^data/fasta/.*\.fasta\.fas$",
            r"(?i)^data/raw/.*\.(d|d\.zip|raw|mgf|mzml|mzbin|htrms)$",
        ]
    )
    exclusion_patterns_zip: list[str] = field(default_factory=lambda: [r"\.sne$"])
    inclusion_folders_zip: list[str] = field(default_factory=lambda: ["data"])
    archive_repository: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> ProjectArchivistSettings:
        instance = cls()
        instance.update_from_dict(data)
        return instance

    def update_from_dict(self, data: dict) -> None:
        _list_str_fields = {
            "exclusion_patterns_archive",
            "exclusion_patterns_zip",
            "inclusion_folders_zip",
        }
        _optional_str_fields = {"archive_repository"}
        for key, value in data.items():
            if key in _list_str_fields:
                if not isinstance(value, list) or not all(
                    isinstance(v, str) for v in value
                ):
                    logger.warning(
                        "ProjectArchivistSettings: %r expected list[str], got %s"
                        " - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                setattr(self, key, value)
            elif key in _optional_str_fields:
                if value is not None and not isinstance(value, str):
                    logger.warning(
                        "ProjectArchivistSettings: %r expected str or null, got %s"
                        " - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                setattr(self, key, value)
            else:
                logger.warning(
                    "ProjectArchivistSettings: unknown key %r - ignoring.", key
                )
