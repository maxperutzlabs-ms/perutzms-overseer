from __future__ import annotations

import contextlib
import os
import pathlib
import uuid
from collections.abc import Generator


@contextlib.contextmanager
def write_and_replace(path: pathlib.Path) -> Generator[pathlib.Path]:
    """Write a file under a temporary name and move it into place when it is complete.

    Write to the yielded path inside the `with` block. If the block or the move raises
    an error, the temporary file is deleted and an existing file at `path` stays
    unchanged.

    Args:
        path: The final path of the file. An existing file is replaced.

    Yields:
        A temporary path in the same folder. The file does not exist yet.
    """
    # The name must not match a file type that the tools scan for, such as '.fasta'
    temporary_path = path.with_name(f"overseer_{uuid.uuid4().hex[:8]}.tmp")
    try:
        yield temporary_path
        os.replace(temporary_path, path)
    except BaseException:
        # An error while deleting must not hide the first one
        with contextlib.suppress(OSError):
            temporary_path.unlink()
        raise
