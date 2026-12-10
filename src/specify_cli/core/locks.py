"""Inter-process project lock for Core installation state."""

from __future__ import annotations

import contextlib
import errno
import os
import time
from collections.abc import Iterator
from pathlib import Path


def ensure_safe_directory(project_root: Path, directory: Path) -> None:
    """Create *directory* below *project_root* without following symlinks.

    Raises ``ValueError`` when a component is a symlink, is not a directory,
    or resolves outside the project root.
    """
    root = project_root.resolve()
    try:
        rel = directory.relative_to(project_root)
    except ValueError:
        raise ValueError(f"Directory escapes project root: {directory}") from None
    if ".." in rel.parts:
        raise ValueError(f"Noncanonical directory path: {rel.as_posix()}")
    current = project_root
    for part in rel.parts:
        current = current / part
        label = current.relative_to(project_root).as_posix()
        if current.is_symlink():
            raise ValueError(f"Refusing to use symlinked directory: {label}")
        if not current.exists():
            current.mkdir()
        elif not current.is_dir():
            raise ValueError(f"Path is not a directory: {label}")
        try:
            current.resolve().relative_to(root)
        except (OSError, ValueError):
            raise ValueError(f"Directory escapes project root: {label}") from None


@contextlib.contextmanager
def exclusive_project_lock(project_root: Path, lock_name: str) -> Iterator[None]:
    """Hold an exclusive lock on ``.specify/<lock_name>``.

    Every failure to acquire the lock is raised as ``OSError``.
    """
    lock_dir = project_root / ".specify"
    try:
        ensure_safe_directory(project_root, lock_dir)
    except ValueError as exc:
        raise OSError(str(exc)) from exc
    lock_file = lock_dir / lock_name
    if lock_file.is_symlink():
        raise OSError(f"Refusing to use symlinked lock: {lock_file}")
    flags = os.O_RDWR | os.O_CREAT
    flags |= getattr(os, "O_NOFOLLOW", 0)
    flags |= getattr(os, "O_CLOEXEC", 0)
    fd = os.open(lock_file, flags, 0o600)
    try:
        if os.name == "nt":
            import msvcrt

            if os.fstat(fd).st_size == 0:
                os.write(fd, b"\0")
            while True:
                os.lseek(fd, 0, os.SEEK_SET)
                try:
                    msvcrt.locking(fd, msvcrt.LK_NBLCK, 1)
                    break
                except OSError as exc:
                    if exc.errno not in (errno.EACCES, errno.EDEADLK):
                        raise
                    time.sleep(0.05)
        else:
            import fcntl

            fcntl.flock(fd, fcntl.LOCK_EX)
        yield
    finally:
        os.close(fd)
