from __future__ import annotations

import contextlib
import logging
import os
import pathlib
import shutil
import uuid
from collections.abc import Generator, Iterable
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)


@dataclass
class CopyReport:
    """The result of copying several files.

    Attributes:
        copied: The names of the copied files.
        not_copied: The reason for each file that was not copied, by file name.
    """

    copied: list[str] = field(default_factory=list)
    not_copied: dict[str, str] = field(default_factory=dict)

    def summarize(self) -> str:
        """Return a message for the user that names all files."""
        sections = []
        if self.copied:
            sections.append("\n".join(["Copied:", *self.copied]))
        if self.not_copied:
            lines = [f"{name}: {reason}" for name, reason in self.not_copied.items()]
            sections.append("\n".join(["Not copied:", *lines]))
        return "\n\n".join(sections)


def copy_files(
    file_paths: Iterable[pathlib.Path], directory: pathlib.Path
) -> CopyReport:
    """Copy files into a directory and report the ones that were not copied.

    A file that cannot be copied does not stop the others. Existing files are not
    replaced, and a failed copy leaves no partly written file. The result for each file
    is logged.

    Args:
        file_paths: The files to copy.
        directory: The existing directory to copy the files into.

    Returns:
        The names of the copied files, and of the others with the reason.
    """
    report = CopyReport()
    for file_path in file_paths:
        target_path = directory / file_path.name
        try:
            if target_path.exists():
                reason = "a file with this name already exists in the destination"
            elif not file_path.exists():
                reason = "the file does not exist or cannot be accessed"
            else:
                with write_and_replace(target_path) as temporary_path:
                    shutil.copy2(file_path, temporary_path)
                report.copied.append(file_path.name)
                logger.info("File copied: %s", target_path)
                continue
        except OSError as error:
            reason = error.strerror or str(error)
        report.not_copied[file_path.name] = reason
        logger.warning("File not copied: %s (%s)", file_path, reason)
    return report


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
