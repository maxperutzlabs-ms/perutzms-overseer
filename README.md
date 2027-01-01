# PerutzMS Overseer

[![CI](https://github.com/maxperutzlabs-ms/perutzms-overseer/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/maxperutzlabs-ms/perutzms-overseer/actions/workflows/ci.yml)
![Python 3.15](https://img.shields.io/badge/python-3.15-blue)
[![License: Apache 2.0](https://img.shields.io/badge/license-Apache%202.0-blue)](LICENSE)

PerutzMS Overseer is a Windows app for setting up and managing proteomics mass spectrometry projects. It creates the project folders, collects FASTA files and notebooks, lists the raw files in a table and archives finished projects.

It is a tool of the mass spectrometry facility of the Max Perutz Labs in Vienna and follows the conventions of this facility, such as a fixed folder layout and the names of `timsHT` raw files. Others are welcome to use it, but the folders of a new project cannot be changed.

![The main window with a loaded example project](docs/screenshot.png)

## Requirements

- Windows
- An internet connection for installing each version (for the executable, at its first start), and for downloading the contaminants FASTA

You do not need to install Python.

## Installation

Install the app with [uv](https://docs.astral.sh/uv/), a free tool that installs Python programs. If you cannot install uv on your computer, use the [executable](#alternative-executable) instead.

### With uv (recommended)

1. Install uv as described in its [installation guide](https://docs.astral.sh/uv/getting-started/installation/). If you already have uv, update it, for example with `uv self update`, because older versions may not know the Python version that the app needs.
2. Look up the newest version on the [Releases](../../releases) page. Open a new PowerShell window and run this command, with the number of this version, for example `0.5.0`, instead of `<version>`:

   ```powershell
   uv tool install --managed-python --python 3.15 https://github.com/maxperutzlabs-ms/perutzms-overseer/archive/refs/tags/v<version>.zip
   ```

   This also downloads Python if needed.

3. Start the app:

   ```powershell
   perutzms-overseer
   ```

   If PowerShell does not find this command, run `uv tool update-shell` and open a new PowerShell window.

Use the same command for every later start. uv does not add the app to the Start menu.

To update the app, close it and run the command of step 2 with the number of the new version. `uv tool upgrade` does not find new versions, because the address contains the version.

To uninstall the app, run:

```powershell
uv tool uninstall perutzms-overseer
```

### Alternative: executable

The executable does not need uv.

1. Download `perutzms-overseer-<version>.exe` from the [Releases](../../releases) page.
2. Optional: check the download. Open PowerShell in the folder of the file, run the command below and compare the result with the SHA-256 checksum that GitHub lists for the file. Upper and lower case do not matter.

   ```powershell
   Get-FileHash .\perutzms-overseer-<version>.exe
   ```

3. Double-click the file. It is not signed, so Windows SmartScreen probably shows the warning "Windows protected your PC". To continue, click "More info" and then "Run anyway".
4. At the first start, the app downloads Python and everything else it needs. This can take a few minutes, in which you see only a console window. Do not close it. Later starts use the installed files.

If the first start was interrupted and the app does not start anymore, run this command in the folder of the file:

```powershell
.\perutzms-overseer-<version>.exe self restore
```

To uninstall a version, run this command in the folder of the file, and then delete the file:

```powershell
.\perutzms-overseer-<version>.exe self remove
```

### Good to know

- The console or PowerShell window stays open while you use the app. It shows messages that help with troubleshooting. Closing it also closes the app.
- Your settings and the log file are in `%LOCALAPPDATA%\perutzms\perutzms-overseer`, for both ways of installation. They stay there when you uninstall the app.

## Using the app

Start with the project at the top of the window. Click "Select Project" to choose a folder, or enter the path of a new one. "Create Project Directory" creates the folders below and loads the project. For an existing project, click "Load Project". All tools then use the folders of this project.

```text
my_project/
├── data/
│   ├── raw/             raw files and their metadata table
│   ├── processed/
│   ├── post_processed/
│   ├── fasta/           FASTA files
│   └── external/
├── notebooks/           Jupyter notebooks
├── references/
├── reports/
└── src/
```

Then choose a tool on the left:

- **Fasta Manager** copies FASTA files into the project and downloads the [contaminants FASTA](https://github.com/maxperutzlabs-ms/perutz-ms-contaminants) of the facility. It combines the ticked files into one FASTA file, for FragPipe also with decoys.
- **Notebook Manager** copies Jupyter notebooks, for example your templates, into the project.
- **Rawfile Analyzer** saves a table of the Thermo `.raw` files and Bruker `.d` folders in `data/raw`, with the acquisition time (from the time stamp of the file), file size, run number and injected amount. The injected amount is read from file names such as `sample_50p_01.raw` (50 %). The run number is the number at the end of the file name if all files are `timsHT` files with such a number. Otherwise, the files are numbered by acquisition time.
- **Project Archivist** copies the project to a destination that you select, without raw data and temporary files. See [What a project archive contains](#what-a-project-archive-contains).

Tooltips explain the buttons.

## Settings

The button "Open settings" below the log panel opens the settings file. Changes take effect after a restart of the app. For example, `repository_path` under `fasta_manager` and under `notebook_manager` sets the folder in which the dialog for copying files opens.

Each minor version of the app has its own file, `%LOCALAPPDATA%\perutzms\perutzms-overseer\<major>.<minor>\config.yaml`, for example in the folder `0.5` for all 0.5 versions. It is created with the default settings at the first start. Settings of earlier versions are not transferred: copy your own values, such as folder paths, but not the whole file, because it contains the old defaults.

## What a project archive contains

The Project Archivist creates a folder with the name of the project in the selected destination. The `data` folder is stored in a zip file, except for Spectronaut files (`.sne`), which are copied. Everything else is copied, and each Jupyter notebook also gets an HTML version.

With the default settings, these files and folders are **not** archived:

- In `data/raw`, including its subfolders: raw data and converted raw data, which are files and folders ending in `.raw`, `.d`, `.d.zip`, `.mgf`, `.mzML`, `.mzBIN` or `.htrms`.
- In `data/processed`, including its subfolders: everything named exactly `p0` or `n0` (temporary MaxQuant folders).
- In `data/fasta`, including its subfolders: index files ending in `.pepindex` or `.fasta.fas`.
- Python environments (`.venv`) and notebook backups (`.ipynb_checkpoints`) anywhere in the project, and the folders `src/__pycache__` and `src/.mypy_cache`.

Regardless of the settings, empty folders and the content of links to other folders are not archived either.

Before archiving starts, a dialog lists what will be skipped. The file `archive_summary.txt` in the archive contains the same list. Empty folders are not listed.

An existing archive is never changed. If the folder exists already, the new archive gets the date in its name, for example `project_2026-12-24`. A folder ending in `.incomplete` is an unfinished archive, for example after an error or a cancel. Do not delete a project that has only such a folder.

## Log file

The button "Open log folder" below the log panel opens the folder with the log file, `%LOCALAPPDATA%\perutzms\perutzms-overseer\Logs\overseer.log`.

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

## Building and releasing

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
git tag -a v<version> -m "Release version <version>"
git push origin v<version>
```

The workflow builds and smoke tests `perutzms-overseer-<version>.exe` and attaches it to a new GitHub release, with the changelog entry as release notes. Do not move or delete a version tag afterwards, because the uv command under [Installation](#with-uv-recommended) downloads the source archive of the tag.

To test a build without releasing, run the "Build executable" workflow by hand from the Actions tab. The executable is attached to the run as the artifact `exe`.
