import dataclasses
import logging
import pathlib

import platformdirs
import yaml

from perutz_ms_overseer import __version__ as APP_VERSION

APPNAME = "perutzms-overseer"
logger = logging.getLogger(__name__)


def get_config_dir() -> pathlib.Path:
    major, minor, *_ = APP_VERSION.split(".")
    base = pathlib.Path(platformdirs.user_data_dir(APPNAME, appauthor=False))
    return base / f"{major}.{minor}"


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
