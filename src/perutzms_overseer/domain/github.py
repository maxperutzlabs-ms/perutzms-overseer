import pathlib

import requests

from perutzms_overseer.domain.files import write_and_replace


def download_github_file(download_url: str, save_path: pathlib.Path):
    """Download a file from a GitHub repository using its download URL.

    Args:
        download_url: Direct download URL for the file
        save_path: Path where the file should be saved.
    """
    try:
        # Download and save the file
        response = requests.get(download_url)
        response.raise_for_status()

        with write_and_replace(save_path) as temporary_path:
            temporary_path.write_bytes(response.content)

    except requests.exceptions.RequestException as e:
        raise Exception(f"Failed to download file: {str(e)}") from e
    except OSError as e:
        raise Exception(f"Failed to save file: {str(e)}") from e


def github_file_exists(url: str) -> bool:
    """Check if a file exists at the given URL.

    Args:
        url: The URL to check

    Returns:
        True if the file exists and is accessible, False otherwise
    """
    try:
        response = requests.head(url, allow_redirects=True)
        return response.status_code == 200
    except requests.exceptions.RequestException:
        return False
