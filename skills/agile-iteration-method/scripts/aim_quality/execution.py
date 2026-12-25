# GENERATED FILE. DO NOT EDIT DIRECTLY. Generated from canonical Agile Iteration Method sources. Regenerate with: python3 scripts/build_public_skill.py
# Source: scripts/aim_quality/execution.py
"""Bound explicit AIM checks. Only the host can isolate files and network access."""
from __future__ import annotations

import os
from pathlib import Path
import signal
import subprocess
import threading
import time

MAX_OUTPUT_BYTES = 1_000_000
TIMEOUT_SECONDS = 600


class StopUnconfirmed(ValueError):
    """The caller must retain the checkout for the host to reconcile."""


def host_command(repo, command, launcher, required):
    """Use only an explicitly selected host launcher, never a project setting."""
    if not command:
        raise ValueError('Supply an explicit trusted check.')
    if launcher is None:
        if required:
            raise ValueError('This check requires a host sandbox launcher.')
        return command
    path = Path(launcher)
    if not path.is_absolute():
        raise ValueError('Select a trusted sandbox launcher by absolute path.')
    try:
        path = path.resolve(strict=True)
    except (OSError, RuntimeError):
        raise ValueError('The host sandbox launcher is unavailable.') from None
    if path.is_relative_to(repo.resolve()) or not path.is_file() or not os.access(path, os.X_OK):
        raise ValueError('Use an executable host sandbox launcher outside the project.')
    # Both receipt digests and replay checks use the actual argument vector.
    return [str(path), *command]


def _environment():
    # Do not inherit project search paths, credential stores, proxy settings
    # or language startup hooks from the coordinator.
    env = dict(PATH=os.defpath, PYTHONNOUSERSITE='1', PYTHONDONTWRITEBYTECODE='1', PYTHONUTF8='1')
    if os.name == 'nt':
        env['SystemRoot'] = os.environ['SystemRoot']
        env['PATH'] = str(Path(env['SystemRoot']) / 'System32')
    return env


def _stop(process):
    """Stop remaining foreground work before Git inspects or removes a checkout."""
    if os.name == 'posix':
        try:
            os.killpg(process.pid, signal.SIGKILL)
        except ProcessLookupError:
            pass
        process.wait(timeout=5)
        # The leader can exit before its children release their files.
        until = time.monotonic() + 1
        while True:
            try:
                os.killpg(process.pid, 0)
            except ProcessLookupError:
                return
            if time.monotonic() >= until:
                raise OSError('Check process group still present.')
            time.sleep(.01)
    elif process.returncode is None:
        # A host sandbox must own descendants that detach from their parent.
        taskkill = Path(os.environ['SystemRoot']) / 'System32/taskkill.exe'
        try:
            result = subprocess.run([str(taskkill), '/T', '/F', '/PID', str(process.pid)],
                                    env=_environment(), stdin=subprocess.DEVNULL,
                                    stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, timeout=5)
            if result.returncode:
                raise OSError('Host could not stop the check tree.')
        finally:
            process.kill()
            process.wait(timeout=5)


def _read(process, deadline):
    """Drain both pipes concurrently. Never buffer stderr or unbounded stdout."""
    stdout = bytearray()
    ready = threading.Event()
    lock = threading.Lock()
    remaining = MAX_OUTPUT_BYTES
    open_pipes = 2
    error = None

    def drain(pipe):
        nonlocal remaining, open_pipes, error
        try:
            with pipe:
                while not ready.is_set():
                    chunk = pipe.read(16384)
                    if not chunk:
                        break
                    with lock:
                        remaining -= len(chunk)
                        if remaining < 0:
                            error = 'Check exceeded the combined output limit.'
                            ready.set()
                            return
                        if pipe is process.stdout:
                            stdout.extend(chunk)
        except OSError:
            with lock:
                error = 'Could not read check output.'
        finally:
            with lock:
                open_pipes -= 1
                if not open_pipes or error:
                    ready.set()

    for stream in (process.stdout, process.stderr):
        threading.Thread(target=drain, args=(stream,), daemon=True).start()
    if not ready.wait(deadline - time.monotonic()):
        ready.set()
        raise ValueError('Check timed out.')
    if error:
        raise ValueError(error)
    try:
        status = process.wait(timeout=max(0, deadline - time.monotonic()))
    except subprocess.TimeoutExpired:
        raise ValueError('Check timed out.') from None
    if status:
        raise ValueError('Test check failed. A crash is not an observed regression.')
    return bytes(stdout)


def run_check(repo, command):
    """Run an authorized foreground check, never echo its arguments or raw errors."""
    if (not isinstance(command, list) or not command or not all(isinstance(s, str) for s in command)
            or not command[0].strip() or any('\0' in s for s in command)):
        raise ValueError('Supply an explicit trusted check argument list.')
    deadline = time.monotonic() + TIMEOUT_SECONDS
    try:
        process = subprocess.Popen(command, cwd=repo, stdin=subprocess.DEVNULL,
                                   stdout=subprocess.PIPE, stderr=subprocess.PIPE, bufsize=0,
                                   env=_environment(), start_new_session=os.name == 'posix')
    except (OSError, ValueError):
        raise ValueError('Could not launch the trusted check.') from None
    try:
        return _read(process, deadline)
    finally:
        try:
            _stop(process)
        except (OSError, subprocess.TimeoutExpired):
            raise StopUnconfirmed('Unable to confirm check termination. Inspect the host before retrying.') from None
