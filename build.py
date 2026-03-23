import os
import re
import subprocess
import sys
from pathlib import Path


def get_version() -> str:
    init_file = Path("src/perutz_ms_overseer/__init__.py")
    content = init_file.read_text(encoding="utf-8")
    match = re.search(r'^__version__\s*=\s*["\']([^"\']+)["\']', content, re.MULTILINE)
    if not match:
        raise RuntimeError("Could not determine version from __init__.py")
    return match.group(1)


def main() -> None:
    version = get_version()
    dist_dir = Path("dist")

    # Step 1: Build the wheel
    print(f"Building wheel for perutz-ms-overseer {version} ...")
    subprocess.run(["uv", "build", "--wheel", "--out-dir", str(dist_dir)], check=True)

    # Locate the built wheel
    wheels = list(dist_dir.glob("perutz_ms_overseer-*.whl"))
    if not wheels:
        raise RuntimeError("No wheel found in dist/ after build.")
    wheel_path = max(wheels, key=lambda w: w.stat().st_mtime).resolve()
    print(f"Wheel built: {wheel_path}")

    # Step 2: Build the PyApp bootstrapper via cargo
    print("Building PyApp bootstrapper (this may take a while on first run) ...")
    env = os.environ.copy()
    env["PYAPP_PROJECT_NAME"] = "perutz-ms-overseer"
    env["PYAPP_PROJECT_VERSION"] = version
    env["PYAPP_PROJECT_PATH"] = str(wheel_path)
    env["PYAPP_PYTHON_VERSION"] = "3.12"
    env["PYAPP_EXEC_SPEC"] = "perutz_ms_overseer.gui.app:main"

    subprocess.run(
        ["cargo", "install", "pyapp", "--root", str(dist_dir)],
        env=env,
        check=True,
    )

    # Step 3: Rename the output binary
    if sys.platform == "win32":
        pyapp_bin = dist_dir / "bin" / "pyapp.exe"
        output_name = f"perutz-ms-overseer-{version}.exe"
    else:
        pyapp_bin = dist_dir / "bin" / "pyapp"
        output_name = f"perutz-ms-overseer-{version}.exe"

    if not pyapp_bin.exists():
        raise RuntimeError(f"Expected PyApp binary not found: {pyapp_bin}")

    output_path = dist_dir / output_name
    pyapp_bin.rename(output_path)
    print(f"\nBuild complete! Executable: {output_path}")


if __name__ == "__main__":
    main()
