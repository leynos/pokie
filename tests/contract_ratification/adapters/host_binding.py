"""Host sketches for binding visibility (INV-BIND-1 and CX-34).

A host sketch is a generated Python namespace and guard experiment executed
in-process to observe host binding behaviour. This module provides the
`CommitAfterGuard`, `NativeMatch` and `TentativeCommit` adapters consumed by
`tests/test_contract_binding.py`; each exposes the `ports.BindingSemantics`
method and reports the namespace left after a guard.
"""

import typing as typ

from contract_ratification import ports

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

_CHANGED = (
    "def _changed(candidate):",
    "    return candidate != port",
    "_missing = object()",
)
"""The helper every guard experiment imports; it reads committed globals."""


def _guard_expr(guard: ports.BindingGuard) -> str:
    """Render one guard expression as Python source.

    Returns
    -------
    str

    Raises
    ------
    TypeError
        If the guard variant is unsupported.
    """
    match guard:
        case ports.BindingConst(value=value):
            return "True" if value else "False"
        case ports.BindingCompare(left=left, operator=operator, right=right):
            return f"{left} {operator} {right}"
        case ports.BindingHelper(name=name):
            return f"_changed({name})"
    message = f"unsupported guard: {guard!r}"
    raise TypeError(message)


def _guard_defs(cases: cabc.Sequence[ports.BindingCase]) -> list[str]:
    """Render one guard function per case, with candidates as parameters.

    Returns
    -------
    list[str]
    """
    lines: list[str] = []
    for index, case in enumerate(cases):
        lines += [
            f"def _guard{index}({', '.join(case.names)}):",
            f"    return {_guard_expr(case.guard)}",
        ]
    return lines


def _assign(names: tuple[str, ...]) -> str | None:
    """Render a tuple-target assignment for the commit, if any.

    Returns
    -------
    str | None
    """
    if not names:
        return None
    source = "_subject[0]" if len(names) == 1 else "_subject"
    return f"{', '.join(names)} = {source}"


def _length_test(case: ports.BindingCase) -> str:
    """Render the pattern-length condition for one case.

    Returns
    -------
    str
    """
    return f"if not _matched and len(_subject) == {len(case.names)}:"


def _prelude(cases: cabc.Sequence[ports.BindingCase]) -> list[str]:
    """Render the shared helper, guard definitions, and subject setup.

    Returns
    -------
    list[str]
    """
    return [*_CHANGED, *_guard_defs(cases), "_subject = subject", "_matched = False"]


def _commit_source(cases: cabc.Sequence[ports.BindingCase]) -> list[str]:
    """Render the chosen sketch: candidates bind only after the guard passes.

    Returns
    -------
    list[str]
    """
    lines = _prelude(cases)
    for index, case in enumerate(cases):
        lines += [_length_test(case), f"    if _guard{index}(*_subject):"]
        assignment = _assign(case.names)
        if assignment is not None:
            lines.append(f"        {assignment}")
        lines.append("        _matched = True")
    return lines


def _native_source(cases: cabc.Sequence[ports.BindingCase]) -> list[str]:
    """Render the rejected sketch: Python's native `match` leaks bindings.

    Returns
    -------
    list[str]
    """
    lines = [*_CHANGED, "_subject = subject"]
    if not cases:
        return lines
    lines.append("match _subject:")
    for case in cases:
        trailing = "," if len(case.names) == 1 else ""
        pattern = "(" + ", ".join(case.names) + trailing + ")"
        lines += [f"    case {pattern} if {_guard_expr(case.guard)}:", "        pass"]
    return lines


def _tentative_case(index: int, case: ports.BindingCase) -> list[str]:
    """Render one tentative-commit case with rollback on rejection.

    Returns
    -------
    list[str]
    """
    lines = [_length_test(case)]
    assignment = _assign(case.names)
    if assignment is not None:
        saved = ", ".join(repr(name) for name in case.names)
        lookup = f"globals().get(name, _missing) for name in ({saved},)"
        lines += [f"    _saved = {{name: {lookup}}}", f"    {assignment}"]
    lines += [f"    if _guard{index}(*_subject):", "        _matched = True"]
    if assignment is not None:
        lines += [
            "    else:",
            "        for _name, _value in _saved.items():",
            "            if _value is _missing:",
            "                globals().pop(_name, None)",
            "            else:",
            "                globals()[_name] = _value",
        ]
    return lines


def _tentative_source(cases: cabc.Sequence[ports.BindingCase]) -> list[str]:
    """Render the rejected sketch: commit candidates before the guard runs.

    Returns
    -------
    list[str]
    """
    lines = _prelude(cases)
    for index, case in enumerate(cases):
        lines += _tentative_case(index, case)
    return lines


def _public(namespace: dict[str, object], prior: ports.Namespace) -> ports.Namespace:
    """Return prior keys plus any new non-internal names.

    Returns
    -------
    ports.Namespace
    """
    result = {key: namespace[key] for key in prior if key in namespace}
    result.update({
        key: value
        for key, value in namespace.items()
        if key not in prior and key != "subject" and not key.startswith("_")
    })
    return result


_RENDERERS = {
    "commit": _commit_source,
    "native": _native_source,
    "tentative": _tentative_source,
}


class _Adapter:
    """Execute one rendered binding strategy over a prior namespace."""

    mode: str = ""

    def namespace_after(
        self,
        prior: ports.Namespace,
        subject: tuple[object, ...],
        cases: tuple[ports.BindingCase, ...],
    ) -> ports.Namespace:
        """Execute the rendered strategy and return the resulting namespace.

        Returns
        -------
        ports.Namespace
        """
        namespace = dict(prior)
        namespace["subject"] = subject
        source = "\n".join(_RENDERERS[self.mode](cases))
        exec(compile(source, "<binding>", "exec"), namespace)  # ruff: ignore[exec-builtin] - the host sketch executes generated Python.
        return _public(namespace, prior)


class CommitAfterGuard(_Adapter):
    """Chosen strategy: candidates stay private until pattern and guard pass."""

    mode = "commit"


class NativeMatch(_Adapter):
    """Rejected strategy: native `match` binds candidates before the guard."""

    mode = "native"


class TentativeCommit(_Adapter):
    """Rejected strategy: candidates are committed before the guard runs."""

    mode = "tentative"
