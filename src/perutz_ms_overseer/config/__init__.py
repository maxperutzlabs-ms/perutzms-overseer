import dataclasses
import logging
import logging.handlers
import pathlib

import platformdirs
import yaml

APPNAME = "perutzms-overseer"
APPAUTHOR = "perutzms"
logger = logging.getLogger(__name__)

_LOG_FILE_MAX_BYTES = 2 * 1024 * 1024  # 2 MB
_LOG_FILE_BACKUP_COUNT = 1
_FILE_LOG_FORMATTER = logging.Formatter(
    "%(asctime)s  %(levelname)-8s  %(name)s - %(message)s",
    datefmt="%Y-%m-%d %H:%M:%S",
)


def get_config_path() -> pathlib.Path:
    return platformdirs.user_config_path(APPNAME, APPAUTHOR) / "config.yaml"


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


def load_user_config() -> dict:
    ensure_user_config()
    with get_config_path().open(encoding="utf-8") as f:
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
