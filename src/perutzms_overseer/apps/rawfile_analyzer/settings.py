import logging
import re
from dataclasses import dataclass

from perutzms_overseer.domain.regex import find_regex_error

logger = logging.getLogger(__name__)


@dataclass
class RawfileAnalyzerSettings:
    rawfile_subdirectory: str = "data/raw"
    metadata_table_name: str = "rawfile_metadata.tsv"
    regex_percentage_pattern: str = r"_(\d{1,3}(?:c\d{1,3})?)p[_\.]"

    @classmethod
    def from_dict(cls, data: dict) -> RawfileAnalyzerSettings:
        instance = cls()
        instance.update_from_dict(data)
        return instance

    def update_from_dict(self, data: dict) -> None:
        _str_fields = {
            "rawfile_subdirectory",
            "metadata_table_name",
            "regex_percentage_pattern",
        }
        for key, value in data.items():
            if key in _str_fields:
                if not isinstance(value, str):
                    logger.warning(
                        "RawfileAnalyzerSettings: %r expected str, got %s - ignoring.",
                        key,
                        type(value).__name__,
                    )
                    continue
                if key == "regex_percentage_pattern":
                    if error := find_regex_error(value):
                        logger.warning(
                            "RawfileAnalyzerSettings: %r is not a valid regular"
                            " expression: %r (%s) - ignoring.",
                            key,
                            value,
                            error,
                        )
                        continue
                    if re.compile(value).groups < 1:
                        logger.warning(
                            "RawfileAnalyzerSettings: %r must contain a capturing"
                            " group in parentheses around the number: %r - ignoring.",
                            key,
                            value,
                        )
                        continue
                setattr(self, key, value)
            else:
                logger.warning(
                    "RawfileAnalyzerSettings: unknown key %r - ignoring.", key
                )
