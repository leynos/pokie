#!/usr/bin/env python3
"""Probe how the process treats a broken output pipe.

Each mode writes many lines to a pipe whose reader closes after one line.
``default`` restores the default SIGPIPE disposition; ``python-default`` keeps
Python's ignored disposition and catches the resulting `BrokenPipeError` in an
action loop.

Usage: ``sigpipe.py MODE``.
"""

import contextlib
import os
import signal
import sys
import threading

_LINES = 200_000


def _redirect_stdout_to(pipes: tuple[int, int]) -> None:
    """Replace standard output with the write end of an internal pipe.

    Parameters
    ----------
    pipes : tuple[int, int]
        The read and write ends returned by `os.pipe`.
    """
    read_fd, write_fd = pipes
    sys.stdout = os.fdopen(write_fd, "w", encoding="utf-8", buffering=1)

    def drain() -> None:
        """Read one line, then close the read end to break the pipe."""
        with os.fdopen(read_fd, "r", encoding="utf-8") as reader:
            reader.readline()

    threading.Thread(target=drain, daemon=True).start()


def _default() -> None:
    """Restore the default SIGPIPE disposition and write until killed."""
    signal.signal(signal.SIGPIPE, signal.SIG_DFL)
    _redirect_stdout_to(os.pipe())
    for index in range(_LINES):
        print(f"line {index}")


def _python_default() -> None:
    """Keep Python's SIGPIPE behaviour and catch `BrokenPipeError`."""
    _redirect_stdout_to(os.pipe())
    for index in range(_LINES):
        with contextlib.suppress(BrokenPipeError):
            print(f"line {index}")


_MODES = {"default": _default, "python-default": _python_default}


if __name__ == "__main__":
    _MODES[sys.argv[1]]()
