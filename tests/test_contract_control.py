"""Host evidence for control transfer (INV-CTL-1 and CX-13 to CX-33).

Compares `host_control` sketches with `control_model.UnwindModel` through
generated cases and `tests/data/swallow_constructs.json`.
"""

import contextlib
import dataclasses
import json
import pathlib
import sqlite3
import typing as typ
import warnings

import hypothesis as hyp
import pytest
from contract_ratification import control_model, ports
from contract_ratification.adapters import host_control
from hypothesis import strategies as st

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

REPOSITORY_ROOT = pathlib.Path(__file__).resolve().parents[1]
"""The checkout root, where the swallow-construct table lives."""


@dataclasses.dataclass(frozen=True, slots=True)
class ConstructRow:
    """One construct from `tests/data/swallow_constructs.json`."""

    name: str
    construct: str
    swallows: bool
    warnings: int


CONSTRUCTS = [
    ConstructRow(**raw)
    for raw in json.loads(
        (REPOSITORY_ROOT / "tests/data/swallow_constructs.json").read_text(
            encoding="utf-8"
        )
    )
]
CONSTRUCT_IDS = [row.name for row in CONSTRUCTS]

NEXT = control_model.Jump(control_model.JumpKind.NEXT)
EXIT = control_model.Jump(control_model.JumpKind.EXIT)


def _jump_strategy(*, in_loop: bool) -> st.SearchStrategy[control_model.Shape]:
    """Return a strategy for one jump legal in the current loop context.

    Returns
    -------
    st.SearchStrategy[control_model.Shape]
    """
    kinds = (
        tuple(control_model.JumpKind)
        if in_loop
        else (control_model.JumpKind.NEXT, control_model.JumpKind.EXIT)
    )
    return st.sampled_from(kinds).map(control_model.Jump)


def _shapes(
    depth: int = 4, *, in_loop: bool = False
) -> st.SearchStrategy[control_model.Shape]:
    """Return a strategy for shapes with at most `depth` nested constructs.

    Returns
    -------
    st.SearchStrategy[control_model.Shape]
    """
    if depth == 0:
        return _jump_strategy(in_loop=in_loop)
    same = _shapes(depth - 1, in_loop=in_loop)
    loop = _shapes(depth - 1, in_loop=True)
    return st.one_of(
        _jump_strategy(in_loop=in_loop),
        st.builds(control_model.For, body=loop),
        st.builds(control_model.While, body=loop),
        st.builds(control_model.TryFinally, body=same),
        st.builds(control_model.TryExceptException, body=same, raises=st.booleans()),
        st.builds(control_model.With, body=same),
        st.builds(control_model.IfRecord, record=st.integers(1, 3), body=same),
    )


SHAPES = _shapes()
RECORDS = st.integers(0, 3).map(lambda count: tuple(range(1, count + 1)))


def _check_unwinding(
    adapter: ports.UnwindSemantics,
    shape: control_model.Shape,
    records: tuple[int, ...],
) -> None:
    """Assert an adapter's trace equals the reference model's trace."""
    expected = control_model.UnwindModel().trace(shape, records)
    actual = adapter.trace(shape, records)
    why = f"shape={shape!r} records={records!r} expected={expected!r} actual={actual!r}"
    assert actual == expected, why


_DEPTH_THREE = [
    control_model.For(control_model.For(control_model.For(NEXT))),
    control_model.While(control_model.While(control_model.While(NEXT))),
    control_model.TryFinally(control_model.TryFinally(control_model.TryFinally(NEXT))),
    control_model.TryExceptException(
        control_model.TryExceptException(control_model.TryExceptException(NEXT))
    ),
    control_model.With(control_model.With(control_model.With(NEXT))),
    control_model.IfRecord(
        1, control_model.IfRecord(1, control_model.IfRecord(1, NEXT))
    ),
]


@hyp.given(shape=SHAPES, records=RECORDS)
@hyp.example(shape=control_model.For(NEXT), records=(1,))
@hyp.example(shape=control_model.While(NEXT), records=(1,))
@hyp.example(shape=control_model.TryFinally(NEXT), records=(1,))
@hyp.example(shape=control_model.TryFinally(control_model.Pass(), NEXT), records=(1, 2))
@hyp.example(shape=control_model.TryFinally(control_model.Pass(), EXIT), records=(1, 2))
@hyp.example(shape=control_model.TryExceptException(NEXT), records=(1,))
@hyp.example(shape=control_model.TryExceptException(NEXT, raises=True), records=(1,))
@hyp.example(shape=control_model.With(NEXT), records=(1,))
@hyp.example(shape=control_model.IfRecord(1, NEXT), records=(1,))
@hyp.example(shape=_DEPTH_THREE[0], records=(1, 2))
@hyp.example(shape=_DEPTH_THREE[1], records=(1, 2))
@hyp.example(shape=_DEPTH_THREE[2], records=(1, 2))
@hyp.example(shape=_DEPTH_THREE[3], records=(1, 2))
@hyp.example(shape=_DEPTH_THREE[4], records=(1, 2))
@hyp.example(shape=_DEPTH_THREE[5], records=(1, 2))
@hyp.example(shape=control_model.IfRecord(1, EXIT), records=(1, 2, 3))
@hyp.example(shape=control_model.IfRecord(3, EXIT), records=(1, 2, 3))
def test_signal_unwinding_matches_model(
    shape: control_model.Shape, records: tuple[int, ...]
) -> None:
    """The chosen lowering matches the reference model for every shape."""
    _check_unwinding(host_control.BaseExceptionSignals(), shape, records)


def _failing_shape(adapter: ports.UnwindSemantics) -> control_model.Shape:
    """Run the unwinding property against an adapter and return the failure.

    Returns
    -------
    control_model.Shape
    """
    seen: list[control_model.Shape] = []

    @hyp.settings(database=None, report_multiple_bugs=False)
    @hyp.given(shape=SHAPES, records=RECORDS)
    def property_(shape: control_model.Shape, records: tuple[int, ...]) -> None:
        """Check one adapter's trace against the model."""
        seen.append(shape)
        _check_unwinding(adapter, shape, records)

    with pytest.raises(AssertionError):
        property_()
    return seen[-1]


def _contains(shape: control_model.Shape, kind: type[object]) -> bool:
    """Return whether a shape contains a node of the given type.

    Returns
    -------
    bool
    """
    if isinstance(shape, kind):
        return True
    match shape:
        case (
            control_model.For(body=body)
            | control_model.While(body=body)
            | control_model.TryExceptException(body=body)
            | control_model.With(body=body)
            | control_model.IfRecord(body=body)
        ):
            return _contains(body, kind)
        case control_model.TryFinally(body=body, final=final):
            return _contains(body, kind) or _contains(final, kind)
        case _:
            return False


NextSignal = type("NextSignal", (BaseException,), {"__module__": __name__})


def _run(
    source: str, filename: str, namespace: dict[str, object], *, capture: bool = False
) -> tuple[dict[str, object], tuple[str, ...]]:
    """Compile and run one experiment and collect syntax warnings.

    Returns
    -------
    tuple[dict[str, object], tuple[str, ...]]
    """
    with warnings.catch_warnings(record=True) as caught:
        warnings.simplefilter("always" if capture else "ignore")
        code = compile(source, filename, "exec")
    exec(code, namespace)  # ruff: ignore[exec-builtin] - runs the construct experiments.
    seen = tuple(
        str(w.message)
        for w in caught
        if capture and issubclass(w.category, SyntaxWarning)
    )
    return namespace, seen


def _raise_next() -> typ.NoReturn:
    """Raise the lowered `next` signal."""
    raise NextSignal


def swallow_outcome(template: str) -> tuple[bool, tuple[str, ...]]:
    """Report whether a construct swallows the `next` signal.

    Returns
    -------
    tuple[bool, tuple[str, ...]]
    """
    namespace: dict[str, object] = {
        "NextSignal": NextSignal,
        "contextlib": contextlib,
    }
    source = template.replace("<JUMP>", "raise NextSignal()")
    seen: tuple[str, ...] = ()
    try:
        _, seen = _run(source, "<construct>", namespace, capture=True)
    except NextSignal:
        return False, seen
    return True, seen


def pending_signal_outcome(template: str, *, is_checked: bool) -> str:
    """Run one construct under a pending-signal check.

    Returns
    -------
    str
    """
    body = "\n".join(
        f"    {line}" for line in template.replace("<JUMP>", "_jump()").splitlines()
    )
    source = (
        "pending = [False]\n"
        "def _jump():\n"
        "    pending[0] = True\n"
        "    raise NextSignal()\n"
        "def _action():\n"
        f"{body}\n"
        "def _drive():\n"
        "    try:\n"
        "        _action()\n"
        "    except NextSignal:\n"
        "        pending[0] = False\n"
        "        return 'handled'\n"
        "    if is_checked and pending[0]:\n"
        "        return 'suppression'\n"
        "    return 'swallowed'\n"
    )
    namespace: dict[str, object] = {
        "NextSignal": NextSignal,
        "contextlib": contextlib,
        "is_checked": is_checked,
    }
    namespace, _ = _run(source, "<pending>", namespace)
    driver = typ.cast("cabc.Callable[[], str]", namespace["_drive"])
    return driver()


def sqlite_rows_after_next() -> int:
    """Return committed rows left after the signal rolls back sqlite3.

    Returns
    -------
    int
    """
    connection = sqlite3.connect(":memory:")
    try:
        connection.execute("create table t (x)")
        connection.execute("insert into t values (1)")
        connection.commit()
        try:
            with connection:
                connection.execute("insert into t values (2)")
                _raise_next()
        except NextSignal:
            pass
        row = connection.execute("select count(*) from t").fetchone()
        return 0 if row is None else typ.cast("int", row[0])
    finally:
        connection.close()


def bare_break_records() -> tuple[int, ...]:
    """Return the records seen when a bare `break` sits in the record loop.

    Returns
    -------
    tuple[int, ...]
    """
    source = "events = []\nfor NR in [1, 2, 3]:\n    events.append(NR)\n    break\n"
    namespace, _ = _run(source, "<break>", {"events": []})
    events = typ.cast("cabc.Iterable[int]", namespace["events"])
    return tuple(events)


def unwinding_exception_trace() -> tuple[object, ...]:
    """Run a `finally` that raises while the signal unwinds.

    Returns
    -------
    tuple[object, ...]
    """
    source = (
        "events = []\n"
        "try:\n"
        "    try:\n"
        "        raise NextSignal()\n"
        "    finally:\n"
        "        raise ValueError('unwinding')\n"
        "except NextSignal:\n"
        "    events.append(('signal', 'caught'))\n"
        "except ValueError as error:\n"
        "    events.append(('action-failure', str(error)))\n"
        "    events.append(('context', type(error.__context__).__name__))\n"
    )
    namespace, _ = _run(source, "<unwind>", {"NextSignal": NextSignal, "events": []})
    events = typ.cast("cabc.Iterable[object]", namespace["events"])
    return tuple(events)


def test_exception_signals_are_caught_by_user_handler() -> None:
    """Exception-derived signals are swallowed by a user `except Exception:`."""
    shrunk = _failing_shape(host_control.ExceptionSignals())
    why = f"the shrunk shape must contain try_except_exception: {shrunk!r}"
    assert _contains(shrunk, control_model.TryExceptException), why


def test_continue_lowering_fails_in_nested_loops() -> None:
    """Lowering `next` and `exit` to loop control breaks inside user loops."""
    shrunk = _failing_shape(host_control.ContinueLowering())
    why = f"the shrunk shape must contain a user loop: {shrunk!r}"
    has_loop = _contains(shrunk, control_model.For) or _contains(
        shrunk, control_model.While
    )
    assert has_loop, why


@pytest.mark.parametrize("row", CONSTRUCTS, ids=CONSTRUCT_IDS)
def test_swallowing_constructs(row: ConstructRow) -> None:
    """Each construct swallows or propagates a BaseException signal as listed."""
    swallowed, warnings = swallow_outcome(row.construct)
    why = f"construct {row.name}"
    assert swallowed is row.swallows, why
    assert len(warnings) == row.warnings, why
    assert all("finally" in warning for warning in warnings), why


@pytest.mark.parametrize("row", CONSTRUCTS, ids=CONSTRUCT_IDS)
def test_pending_signal_check(row: ConstructRow) -> None:
    """The pending-signal check catches every construct that swallows."""
    checked = pending_signal_outcome(row.construct, is_checked=True)
    unchecked = pending_signal_outcome(row.construct, is_checked=False)
    why = f"construct {row.name}"
    expected_checked = "suppression" if row.swallows else "handled"
    expected_unchecked = "swallowed" if row.swallows else "handled"
    assert checked == expected_checked, why
    assert unchecked == expected_unchecked, why


def test_bare_break_leaves_generated_record_loop() -> None:
    """A bare `break` inside the generated record loop stops all input."""
    seen = bare_break_records()
    assert seen == (1,), f"a bare break must stop after the first record, got {seen}"


def test_context_manager_sees_signal() -> None:
    """`next` is a BaseException signal that sqlite3 sees and rolls back."""
    why = "NextSignal must derive from BaseException only and roll back sqlite3"
    assert issubclass(NextSignal, BaseException), why
    assert not issubclass(NextSignal, Exception), why
    rows = sqlite_rows_after_next()
    assert rows == 1, f"the uncommitted insert must roll back, left {rows} rows"


def test_exception_while_unwinding_wins() -> None:
    """An Exception raised during unwinding replaces the control signal."""
    trace = unwinding_exception_trace()
    why = f"an exception in finally must replace the signal, got {trace!r}"
    assert ("action-failure", "unwinding") in trace, why
    assert ("signal", "caught") not in trace, why
    assert ("context", "NextSignal") in trace, why
