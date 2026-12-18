#!/usr/bin/env python3
"""Probe process exit status and `end:` behaviour for control transfer.

Modes model one rule action calling Python's builtin `exit()`, `sys.exit`, or
raising `KeyboardInterrupt`. They run as a subprocess because each ends the
process.

Usage: ``exit_status.py MODE``; stdin supplies the records.
"""

import builtins
import contextlib
import sys


def _records() -> list[str]:
    """Return the standard-input records.

    Returns
    -------
    list[str]
        The input lines without their terminator.
    """
    return sys.stdin.read().splitlines()


def _builtin_exit() -> None:
    """Call the builtin `exit()` from inside an action.

    The resulting `SystemExit` skips the `end:` block that follows the loop.
    """
    for _ in _records():
        with contextlib.suppress(Exception):
            builtins.exit()  # ruff: ignore[sys-exit-alias] - models a program calling the builtin exit().
    print("end")


def _rule_sysexit() -> None:
    """Call `sys.exit(0)` on the first record."""
    for record in _records():
        if record:
            sys.exit(0)
    print("end")


def _end_sysexit() -> None:
    """Print a summary, then exit with status 3 from `end:`."""
    _records()
    print("summary")
    sys.exit(3)


def _interrupt() -> None:
    """Raise `KeyboardInterrupt` from inside an action.

    Raises
    ------
    KeyboardInterrupt
        Always.
    """
    raise KeyboardInterrupt


_MODES = {
    "builtin-exit": _builtin_exit,
    "rule-sysexit": _rule_sysexit,
    "end-sysexit": _end_sysexit,
    "interrupt": _interrupt,
}


def main() -> None:
    """Run the requested mode."""
    args = sys.argv[1:]
    _MODES[args[0]]()


if __name__ == "__main__":
    main()
