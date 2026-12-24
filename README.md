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
git tag v0.4.0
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
   perutzms-overseer.exe self remove
   ```
