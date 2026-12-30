# PerutzMS Overseer

[![CI](https://github.com/maxperutzlabs-ms/perutzms-overseer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/maxperutzlabs-ms/perutzms-overseer/actions/workflows/ci.yml)
![Python 3.15](https://img.shields.io/badge/python-3.15-blue)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

A GUI application for managing proteomics mass spectrometry projects.

---

## Development

Install the project and its development tools with [uv](https://docs.astral.sh/uv/):

```sh
uv sync
```

Run the code checks:

```sh
uv run ruff check .
uv run ruff format --check .
uv run pyrefly check
uv run pytest
```

Start the app from the source code:

```sh
uv run perutzms-overseer
```

## Building & Releasing

### Prerequisites

- [uv](https://docs.astral.sh/uv/) — Python package manager used for all project tasks.
- [Rust toolchain](https://rustup.rs) — required to compile the PyApp bootstrapper (`cargo` must be on your `PATH`).

### Local build

Run the build script on Windows:

```sh
uv run scripts/build_exe.py
```

This will:
1. Build a Python wheel of `perutzms-overseer` in a temporary folder.
2. Compile the [PyApp](https://github.com/ofek/pyapp) bootstrapper using `cargo`, with the wheel embedded.
3. Produce `dist/perutzms-overseer-<version>.exe`.

The project name, entry point and version are read from `pyproject.toml`, the Python version from `.python-version`. The executable needs network access at its first start, to download Python and install the app's dependencies.

### Release build (CI)

The release workflow (`.github/workflows/release.yml`) builds and publishes a release when a version tag is pushed. Before tagging, set the version in `pyproject.toml` and rename the `## [Unreleased]` heading in `CHANGELOG.md` to `## [<version>] - YYYY-MM-DD`. The workflow checks both and stops if they don't match the tag.

```sh
git tag -a v0.4.0 -m "Release version 0.4.0"
git push origin v0.4.0
```

The workflow builds and smoke tests `perutzms-overseer-<version>.exe` and attaches it to a new GitHub release, with the changelog entry as release notes.

To test a build without releasing, run the "Build executable" workflow by hand from the Actions tab. The executable is attached to the run as the artifact `exe`.

---

## For end users

1. Download `perutzms-overseer-<version>.exe` from the [Releases](../../releases) page.
2. Double-click the `.exe` to run it. On the **first launch** it will download and install Python and all required dependencies (an internet connection is required). This may take a few minutes.
3. **Subsequent launches** use the local cache and start immediately.
4. To uninstall and free disk space, run the following before deleting the `.exe`:
   ```sh
   .\perutzms-overseer-<version>.exe self remove
   ```

### Settings

The button "Open settings" below the log panel opens the settings file. Changes take effect after a restart of the app.

Each minor version of the app has its own file, `%LOCALAPPDATA%\perutzms\perutzms-overseer\<major>.<minor>\config.yaml`, for example in the folder `0.4` for all 0.4 versions. It is created with the default settings at the first start. Settings of earlier versions are not transferred: copy your own values, such as folder paths, but not the whole file, because it contains the old defaults.

### What a project archive contains

The Project Archivist creates a folder with the name of the project in the selected destination. The `data` folder is stored in a zip file, except for Spectronaut files (`.sne`), which are copied. Everything else is copied, and each Jupyter notebook also gets an HTML version.

With the default settings, these files and folders are **not** archived:

- In `data/raw`, including its subfolders: raw data and converted raw data, which are files and folders ending in `.raw`, `.d`, `.d.zip`, `.mgf`, `.mzML`, `.mzBIN` or `.htrms`.
- In `data/processed`, including its subfolders: everything named exactly `p0` or `n0` (temporary MaxQuant folders).
- In `data/fasta`, including its subfolders: index files ending in `.pepindex` or `.fasta.fas`.
- Python environments (`.venv`) and notebook backups (`.ipynb_checkpoints`) anywhere in the project, and the folders `src/__pycache__` and `src/.mypy_cache`.

Regardless of the settings, empty folders and the content of links to other folders are not archived either.

Before archiving starts, a dialog lists what will be skipped. The file `archive_summary.txt` in the archive contains the same list. Empty folders are not listed.

An existing archive is never changed. If the folder exists already, the new archive gets the date in its name, for example `project_2026-12-24`. A folder ending in `.incomplete` is an unfinished archive, for example after an error or a cancel. Do not delete a project that has only such a folder.

### Log file

The button "Open log folder" below the log panel opens the folder with the log file, `%LOCALAPPDATA%\perutzms\perutzms-overseer\Logs\overseer.log`.
