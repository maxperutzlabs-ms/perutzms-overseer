import logging
from dataclasses import dataclass

from perutzms_overseer.domain.regex import find_regex_error

logger = logging.getLogger(__name__)

_CONTAMINANTS_URL = (
    "https://raw.githubusercontent.com/maxperutzlabs-ms/"
    "perutz-ms-contaminants/refs/tags/2026_01/contaminants_2026_01.fasta"
)


@dataclass
class FastaManagerSettings:
    regex_pattern: str = r"(?i).*\.fasta$"
    fasta_subdirectory: str = "data/fasta"
    contaminants_github_url: str = _CONTAMINANTS_URL
    repository_path: str | None = None

    @classmethod
    def from_dict(cls, data: dict) -> FastaManagerSettings:
        instance = cls()
        instance.update_from_dict(data)
        return instance

    def update_from_dict(self, data: dict) -> None:
        _str_fields = {"regex_pattern", "fasta_subdirectory", "contaminants_github_url"}
        _optional_str_fields = {"repository_path"}
        for key, value in data.items():
            if key in _str_fields:
                if not isinstance(value, str):
                    logger.warning(
                        "FastaManagerSettings: %r expected str, got %s - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                if key == "regex_pattern" and (error := find_regex_error(value)):
                    logger.warning(
                        "FastaManagerSettings: %r is not a valid regular expression:"
                        " %r (%s) - ignoring.",
                        key,
                        value,
                        error,
                    )
                    continue
                setattr(self, key, value)
            elif key in _optional_str_fields:
                if value is not None and not isinstance(value, str):
                    logger.warning(
                        "FastaManagerSettings: %r expected str or null, got %s"
                        " - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                setattr(self, key, value)
            else:
                logger.warning("FastaManagerSettings: unknown key %r - ignoring.", key)
