from __future__ import annotations

import pathlib

import requests

from perutzms_overseer.domain.files import write_and_replace


def download_github_file(download_url: str, save_path: pathlib.Path) -> None:
    """Download a file from a GitHub repository using its download URL.

    The file is written under a temporary name and moved into place once complete.

    Args:
        download_url: Direct download URL for the file.
        save_path: Path where the file should be saved.

    Raises:
        requests.exceptions.RequestException: If the download fails.
        OSError: If the file cannot be saved.
    """
    response = requests.get(download_url, timeout=(5, 30))
    response.raise_for_status()

    with write_and_replace(save_path) as temporary_path:
        temporary_path.write_bytes(response.content)
