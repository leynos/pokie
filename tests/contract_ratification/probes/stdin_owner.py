#!/usr/bin/env python3
"""Probe who owns standard input when a program reads it.

Modes model an unguarded text read, a guarded `sys.stdin` replacement, and a
child process that inherits or does not inherit descriptor 0.

Usage: ``stdin_owner.py MODE``; stdin supplies three records.
"""

import io
import os
import subprocess  # ruff: ignore[suspicious-subprocess-import] - the probe must observe a child process inheriting descriptor 0.
import sys
import typing as typ


class OwnershipError(Exception):
    """Raised when user code reads a guarded standard input."""


class Guard:
    """A ``sys.stdin`` replacement whose read methods raise `OwnershipError`."""

    encoding = "utf-8"

    def isatty(self) -> bool:  # ruff: ignore[no-self-use] - mimics the text-stream protocol.
        """Return ``False``; the guard is never a terminal.

        Returns
        -------
        bool
        """
        return False

    def fileno(self) -> int:  # ruff: ignore[no-self-use] - mimics the text-stream protocol.
        """Refuse descriptor access so ``input()`` cannot bypass the guard.

        Raises
        ------
        io.UnsupportedOperation
            Always.
        """
        message = "fileno"
        raise io.UnsupportedOperation(message)

    def read(self, *args: object) -> str:  # ruff: ignore[no-self-use] - mimics the text-stream protocol.
        """Refuse a read.

        Raises
        ------
        OwnershipError
            Always.
        """
        raise OwnershipError

    def readline(self, *args: object) -> str:  # ruff: ignore[no-self-use] - mimics the text-stream protocol.
        """Refuse a read.

        Raises
        ------
        OwnershipError
            Always.
        """
        raise OwnershipError

    def readlines(self, *args: object) -> list[str]:  # ruff: ignore[no-self-use] - mimics the text-stream protocol.
        """Refuse a read.

        Raises
        ------
        OwnershipError
            Always.
        """
        raise OwnershipError

    def __iter__(self) -> typ.NoReturn:
        """Refuse iteration.

        Raises
        ------
        OwnershipError
            Always.
        """
        raise OwnershipError

    def close(self) -> None:
        """Do nothing; the guard owns no descriptor."""


def _take_descriptor() -> int:
    """Duplicate descriptor 0 and point descriptor 0 at the null device.

    Returns
    -------
    int
        The private duplicated descriptor.
    """
    private = os.dup(0)
    null_fd = os.open(os.devnull, os.O_RDONLY)
    os.dup2(null_fd, 0)
    os.close(null_fd)
    return private


def _read_records(descriptor: int) -> list[bytes]:
    """Read every record from a descriptor.

    Parameters
    ----------
    descriptor : int
        The descriptor to read.

    Returns
    -------
    list[bytes]
        The raw records, without terminators.
    """
    with os.fdopen(descriptor, "rb") as stream:
        return stream.read().splitlines()


def _guarded() -> None:
    """Read through the guarded ``sys.stdin`` and report the failure."""
    private = _take_descriptor()
    sys.stdin = typ.cast("typ.TextIO", Guard())
    try:
        sys.stdin.readline()
    except OwnershipError:
        print("ownership-error")
    finally:
        os.close(private)


def _unguarded() -> None:
    """Let a text read buffer the stream before a binary reader starts."""
    sys.stdin.readline()
    records = sys.stdin.buffer.read().splitlines()
    print(f"driver records: {len(records)}")


def _run_child_then_report(descriptor: int) -> None:
    """Run a child `wc -l`, then report records read from a descriptor.

    Parameters
    ----------
    descriptor : int
        The descriptor the driver reads after the child exits.
    """
    subprocess.run(
        ["/usr/bin/wc", "-l"],
        stdout=subprocess.DEVNULL,
        check=False,
        timeout=10,
    )
    records = _read_records(descriptor)
    print(f"driver records: {len(records)}")


def _child_null() -> None:
    """Give the child end-of-file, then read the driver's private duplicate."""
    private = _take_descriptor()
    _run_child_then_report(private)


def _child_inherit() -> None:
    """Let a child consume descriptor 0 before the driver reads it."""
    _run_child_then_report(0)


_MODES = {
    "guarded": _guarded,
    "unguarded": _unguarded,
    "child-null": _child_null,
    "child-inherit": _child_inherit,
}


if __name__ == "__main__":
    mode = sys.argv[1]
    _MODES[mode]()
