import dataclasses
import logging
import logging.handlers
import pathlib

import platformdirs
import yaml

from perutz_ms_overseer import __version__ as APP_VERSION

APPNAME = "perutzms-overseer"
logger = logging.getLogger(__name__)

_LOG_FILE_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
_LOG_FILE_BACKUP_COUNT = 1
_FILE_LOG_FORMATTER = logging.Formatter(
    "%(asctime)s  %(levelname)-8s  %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def get_config_dir() -> pathlib.Path:
    major, minor, *_ = APP_VERSION.split(".")
    base = pathlib.Path(platformdirs.user_data_dir(APPNAME, appauthor=False))
    return base / f"{major}.{minor}"


def get_log_path() -> pathlib.Path:
    return get_config_dir() / "overseer.log"


def setup_file_logging() -> None:
    """Attach a rotating file handler to the root logger."""
    get_config_dir().mkdir(parents=True, exist_ok=True)
    handler = logging.handlers.RotatingFileHandler(
        get_log_path(),
        maxBytes=_LOG_FILE_MAX_BYTES,
        backupCount=_LOG_FILE_BACKUP_COUNT,
        encoding="utf-8",
    )
    handler.setLevel(logging.DEBUG)
    handler.setFormatter(_FILE_LOG_FORMATTER)
    logging.getLogger().addHandler(handler)


def user_config_path() -> pathlib.Path:
    return get_config_dir() / "config.yaml"


def ensure_user_config() -> None:
    path = user_config_path()
    if not path.exists():
        path.parent.mkdir(parents=True, exist_ok=True)
        _write_default_config(path)
        logger.info("Created default user config at %s", path)


def load_user_config() -> dict:
    ensure_user_config()
    with user_config_path().open(encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


def _write_default_config(path: pathlib.Path) -> None:
    from perutz_ms_overseer.apps.fasta_manager.settings import FastaManagerSettings
    from perutz_ms_overseer.apps.notebook_manager.settings import (
        NotebookManagerSettings,
    )
    from perutz_ms_overseer.apps.project_archivist.settings import (
        ProjectArchivistSettings,
    )
    from perutz_ms_overseer.apps.rawfile_analyzer.settings import (
        RawfileAnalyzerSettings,
    )

    config = {
        "fasta_manager": dataclasses.asdict(FastaManagerSettings()),
        "notebook_manager": dataclasses.asdict(NotebookManagerSettings()),
        "rawfile_analyzer": dataclasses.asdict(RawfileAnalyzerSettings()),
        "project_archivist": dataclasses.asdict(ProjectArchivistSettings()),
    }
    with path.open("w", encoding="utf-8") as f:
        yaml.dump(
            config,
            f,
            default_flow_style=False,
            allow_unicode=True,
            sort_keys=False,
        )
