# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_runtime_lock.py
"""One process lock per authoritative workspace; never remove the lock inode."""

from contextlib import contextmanager
from functools import wraps
import os
from pathlib import Path
import stat
import errno
import time


def _acquire(try_lock, timeout):
    deadline = time.monotonic() + timeout
    while True:
        try:
            try_lock()
            return
        except OSError as exc:
            if not timeout or exc.errno not in (errno.EAGAIN, errno.EACCES, errno.EDEADLK):
                raise
            if time.monotonic() >= deadline:
                raise ValueError("Ledger writer still busy. Reload and retry the same operation.") from exc
            time.sleep(0.025)


@contextmanager
def runtime_lock(state_path: Path, *, timeout=0):
    path = state_path.with_name(".runtime.lock")
    if path.is_symlink():
        raise ValueError("Runtime lock must not be a symbolic link.")
    descriptor = os.open(path, os.O_RDWR | os.O_CREAT | getattr(os, "O_NOFOLLOW", 0), 0o600)
    with os.fdopen(descriptor, "r+b") as handle:
        if not stat.S_ISREG(os.fstat(handle.fileno()).st_mode):
            raise ValueError("Runtime lock must be a regular file.")
        if os.name == "nt":
            import msvcrt
            if not os.fstat(handle.fileno()).st_size:
                handle.write(b"\0")
                handle.flush()
            handle.seek(0)
            _acquire(lambda: msvcrt.locking(handle.fileno(), msvcrt.LK_NBLCK, 1), timeout)
            try:
                yield
            finally:
                handle.seek(0)
                msvcrt.locking(handle.fileno(), msvcrt.LK_UNLCK, 1)
        else:
            import fcntl
            _acquire(lambda: fcntl.flock(handle.fileno(), fcntl.LOCK_EX | fcntl.LOCK_NB), timeout)
            try:
                yield
            finally:
                fcntl.flock(handle.fileno(), fcntl.LOCK_UN)


def serialized_transition(function):
    @wraps(function)
    def wrapped(repo_root, *, authority_state_path, **kwargs):
        from aim_runtime_contract import _authority_state_path
        with runtime_lock(_authority_state_path(repo_root, authority_state_path)):
            return function(repo_root, authority_state_path=authority_state_path, **kwargs)
    return wrapped
