#!/usr/bin/env python3
"""Probe how a program namespace behaves with `pickle` and `multiprocessing`.

Modes compare a registered ``sys.modules["__main__"]`` module with a plain
dictionary namespace, and exercise a `fork` pool over the registered module.

Usage: ``main_module.py MODE``.
"""

import builtins
import multiprocessing
import pickle  # ruff: ignore[suspicious-pickle-import] - the probe observes pickle support.
import sys
import types
import typing as typ

if typ.TYPE_CHECKING:
    import collections.abc as cabc

_PROGRAM = """\
import dataclasses


@dataclasses.dataclass
class Point:
    x: int


def echo(value):
    return value
"""


def _registered() -> types.ModuleType:
    """Install a pokie-style module as ``sys.modules['__main__']``.

    Returns
    -------
    types.ModuleType
        The installed module, with no ``__file__``.
    """
    module = types.ModuleType("__main__")
    module.__dict__.update({
        "__spec__": None,
        "__loader__": None,
        "__builtins__": builtins,
    })
    sys.modules["__main__"] = module
    exec(compile(_PROGRAM, "<pokie>", "exec"), module.__dict__)  # ruff: ignore[exec-builtin] - the probe executes the fixed program text.
    return module


def _registered_pickle() -> None:
    """Pickle a class defined in the registered module namespace."""
    module = _registered()
    point_cls = typ.cast("cabc.Callable[[int], object]", module.__dict__["Point"])
    point = point_cls(9)
    restored = pickle.loads(pickle.dumps(point))  # ruff: ignore[suspicious-pickle-usage] - round-trips its own value.
    print("pickled" if restored == point else "mismatch")


def _dict_pickle() -> None:
    """Pickle a class defined in a plain dictionary namespace."""
    namespace = {"__name__": "__main__", "__builtins__": builtins}
    exec(compile(_PROGRAM, "<pokie>", "exec"), namespace)  # ruff: ignore[exec-builtin] - the probe executes the fixed program text.
    point_cls = typ.cast("cabc.Callable[[int], object]", namespace["Point"])
    try:
        pickle.dumps(point_cls(9))
    except pickle.PicklingError:
        print("PicklingError")
    else:
        print("pickled")


def _fork_pool() -> None:
    """Map a module-defined function through a `fork` pool."""
    module = _registered()
    context = multiprocessing.get_context("fork")
    with context.Pool(1) as pool:
        print("pool", pool.map(module.__dict__["echo"], [9]))


_MODES = {
    "registered": _registered_pickle,
    "dict": _dict_pickle,
    "fork-pool": _fork_pool,
}


def main() -> None:
    """Run the requested mode."""
    _MODES[sys.argv[1]]()


if __name__ == "__main__":
    main()
