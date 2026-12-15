# Perutz-MS Overseer

A GUI application for managing proteomics mass spectrometry projects.

---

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
1. Build a Python wheel of `perutz-ms-overseer` in a temporary folder.
2. Compile the [PyApp](https://github.com/ofek/pyapp) bootstrapper using `cargo`, with the wheel embedded.
3. Produce `dist/perutz-ms-overseer-<version>.exe`.

The project name, entry point and version are read from `pyproject.toml`, the Python version from `.python-version`. The executable needs network access at its first start, to download Python and install the app's dependencies.

### Release build (CI)

A GitHub Actions workflow automatically builds and publishes a release when a version tag is pushed:

```sh
git tag 0.1.2
git push --tags
```

The resulting `perutz-ms-overseer-<version>.exe` is uploaded automatically as an asset on the corresponding GitHub Release.

---

## For end users

1. Download `perutz-ms-overseer-<version>.exe` from the [Releases](../../releases) page.
2. Double-click the `.exe` to run it. On the **first launch** it will download and install Python and all required dependencies (an internet connection is required). This may take a few minutes.
3. **Subsequent launches** use the local cache and start immediately.
4. To uninstall and free disk space, run the following before deleting the `.exe`:
   ```sh
   perutz-ms-overseer.exe self remove
   ```
