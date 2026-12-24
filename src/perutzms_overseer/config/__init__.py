import dataclasses
import logging
import logging.handlers
import pathlib

import platformdirs
import yaml

from perutzms_overseer import __version__

APPNAME = "perutzms-overseer"
APPAUTHOR = "perutzms"
logger = logging.getLogger(__name__)

_LOG_FILE_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
_LOG_FILE_BACKUP_COUNT = 1
_FILE_LOG_FORMATTER = logging.Formatter(
    "%(asctime)s  %(levelname)-8s  %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)
_CONFIG_HEADER = r"""# Settings of PerutzMS Overseer. Changes need a restart of the app.
# Write network paths in single quotes, for example:
#   archive_repository: '\\server\share\folder'

"""


class UserConfigError(Exception):
    """The settings file cannot be used. The message names the file and the problem."""


def get_config_path() -> pathlib.Path:
    """Return the path of the settings file. Each minor version has its own file."""
    major, minor = __version__.split(".")[:2]
    config_folder = platformdirs.user_config_path(APPNAME, APPAUTHOR)
    return config_folder / f"{major}.{minor}" / "config.yaml"


def get_log_path() -> pathlib.Path:
    return platformdirs.user_log_path(APPNAME, APPAUTHOR) / "overseer.log"


def setup_file_logging() -> None:
    """Attach a rotating file handler to the root logger."""
    get_log_path().parent.mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        get_log_path(),
        maxBytes=_LOG_FILE_MAX_BYTES,
        backupCount=_LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(_FILE_LOG_FORMATTER)
    logging.getLogger().addHandler(handler)


def ensure_user_config() -> None:
    config_path = get_config_path()
    if not config_path.exists():
        config_path.parent.mkdir(parents=True, exist_ok=True)
        _write_default_config(config_path)
        logger.info(f"Created default user config at {config_path}")


def load_user_config() -> dict[str, dict]:
    """Load the settings of each tool, and create the settings file if it is missing.

    Sections that are unknown or have no valid content are ignored with a warning. An
    empty section gives an empty dictionary.

    Returns:
        The settings by section name. Sections that are missing in the file are also
        missing here.

    Raises:
        UserConfigError: If the file cannot be created, read or parsed, or does not
            consist of sections. An existing file is never changed.
    """
    path = get_config_path()
    try:
        ensure_user_config()
        content = yaml.safe_load(path.read_bytes().decode("utf-8"))
    except OSError as error:
        raise UserConfigError(
            f"The settings file {path} cannot be created or opened:"
            f" {error.strerror or error}"
        ) from error
    # Besides YAML errors, impossible dates and text that is not UTF-8 (ValueError)
    except (yaml.YAMLError, ValueError) as error:
        raise UserConfigError(
            f"The settings file {path} has a mistake{_describe_mistake(error)}"
        ) from error

    if content is None:
        return {}
    if not isinstance(content, dict):
        raise UserConfigError(
            f"The settings file {path} has no sections, such as 'fasta_manager:'"
        )
    return _select_valid_sections(content)


def _describe_mistake(error: yaml.YAMLError | ValueError) -> str:
    if isinstance(error, UnicodeDecodeError):
        line = error.object.count(b"\n", 0, error.start) + 1
        return f" in line {line}: a character is not saved in the UTF-8 encoding"
    if isinstance(error, yaml.MarkedYAMLError) and error.problem_mark is not None:
        # The parser can notice a mistake only after the line that contains it
        return f" in or above line {error.problem_mark.line + 1}: {error.problem}"
    return f": {error}"


def _select_valid_sections(content: dict) -> dict[str, dict]:
    known_sections = _create_default_config().keys()
    sections = {}
    for name, settings in content.items():
        if name not in known_sections:
            logger.warning("Settings file: unknown section %r - ignoring.", name)
        elif settings is None:
            sections[name] = {}
        elif not isinstance(settings, dict):
            logger.warning(
                "Settings file: section %r expected settings, got %s - ignoring.",
                name,
                type(settings).__name__,
            )
        else:
            sections[name] = settings
    return sections


def _write_default_config(path: pathlib.Path) -> None:
    with path.open("w", encoding="utf-8") as f:
        f.write(_CONFIG_HEADER)
        yaml.dump(
            _create_default_config(),
            f,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )


def _create_default_config() -> dict[str, dict]:
    from perutzms_overseer.apps.fasta_manager.settings import FastaManagerSettings
    from perutzms_overseer.apps.notebook_manager.settings import (
        NotebookManagerSettings,
    )
    from perutzms_overseer.apps.project_archivist.settings import (
        ProjectArchivistSettings,
    )
    from perutzms_overseer.apps.rawfile_analyzer.settings import (
        RawfileAnalyzerSettings,
    )

    return {
        "fasta_manager": dataclasses.asdict(FastaManagerSettings()),
        "notebook_manager": dataclasses.asdict(NotebookManagerSettings()),
        "rawfile_analyzer": dataclasses.asdict(RawfileAnalyzerSettings()),
        "project_archivist": dataclasses.asdict(ProjectArchivistSettings()),
    }
