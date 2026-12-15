# /// script
# requires-python = ">=3.11"
# dependencies = []
# ///
"""Build a Windows executable of the app with PyApp.

The executable embeds the app's wheel. At first start it downloads Python and
installs the app and its dependencies, so it needs network access.

Usage, from any folder:

    uv run scripts/build_exe.py

Requires uv and the Rust toolchain (cargo) on PATH. Writes
dist/<project-name>-<version>.exe.
"""

import os
import shutil
import subprocess
import sys
import tempfile
import tomllib
from pathlib import Path

PYAPP_VERSION = "0.31.0"

REPO_ROOT = Path(__file__).resolve().parents[1]
DIST_DIR = REPO_ROOT / "dist"


def read_project_config() -> tuple[str, str, str, str]:
    """Return the project's name, version, entry point and Python version.

    The entry point is the console script named like the project in
    [project.scripts]. The Python version comes from .python-version.
    """
    with open(REPO_ROOT / "pyproject.toml", "rb") as file:
        project = tomllib.load(file)["project"]
    name = project["name"]
    scripts = project.get("scripts", {})
    if name not in scripts:
        sys.exit(f"pyproject.toml has no [project.scripts] entry named {name!r}.")
    python_version = (REPO_ROOT / ".python-version").read_text().strip()
    return name, project["version"], scripts[name], python_version


def build_wheel(out_dir: Path) -> Path:
    """Build the project's wheel into out_dir, which must be empty."""
    subprocess.run(
        ["uv", "build", "--wheel", "--out-dir", str(out_dir)],
        cwd=REPO_ROOT,
        check=True,
    )
    wheels = list(out_dir.glob("*.whl"))
    if len(wheels) != 1:
        sys.exit(f"Expected one wheel in {out_dir}, found {len(wheels)}.")
    return wheels[0]


def build_pyapp(
    install_root: Path, wheel: Path, exec_spec: str, python_version: str
) -> Path:
    """Compile the PyApp bootstrapper with the wheel embedded, return the binary."""
    env = os.environ.copy()
    env["PYAPP_PROJECT_PATH"] = str(wheel)
    env["PYAPP_EXEC_SPEC"] = exec_spec
    env["PYAPP_PYTHON_VERSION"] = python_version
    env["PYAPP_UV_ENABLED"] = "1"
    subprocess.run(
        [
            "cargo",
            "install",
            "pyapp",
            "--version",
            PYAPP_VERSION,
            "--locked",
            "--force",
            "--root",
            str(install_root),
        ],
        env=env,
        check=True,
    )
    return install_root / "bin" / "pyapp.exe"


def main() -> None:
    if sys.platform != "win32":
        sys.exit("Building the executable is only supported on Windows.")
    for tool in ("uv", "cargo"):
        if shutil.which(tool) is None:
            sys.exit(
                f"{tool!r} was not found on PATH. See README.md for the requirements."
            )

    name, version, exec_spec, python_version = read_project_config()
    DIST_DIR.mkdir(exist_ok=True)
    output_path = DIST_DIR / f"{name}-{version}.exe"

    # A fresh folder per build, so no wheel or PyApp binary of an earlier build is
    # reused. It is inside dist/ so that the result can be moved with replace().
    with tempfile.TemporaryDirectory(dir=DIST_DIR, prefix="build-") as temp_dir:
        temp_path = Path(temp_dir)

        print(f"Building the wheel of {name} {version} ...")
        wheel = build_wheel(temp_path / "wheel")
        print(f"Wheel built: {wheel.name}")

        print("Compiling the PyApp bootstrapper, which may take a few minutes ...")
        binary = build_pyapp(temp_path / "pyapp", wheel, exec_spec, python_version)
        if not binary.is_file():
            sys.exit(f"The PyApp binary was not found: {binary}")
        binary.replace(output_path)

    print(f"\nBuild complete. Executable: {output_path}")


if __name__ == "__main__":
    main()
