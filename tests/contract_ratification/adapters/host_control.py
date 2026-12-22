"""Host sketches for control transfer (INV-CTL-1 and CX-13 to CX-33).

A host sketch is rendered Python executed in-process to observe host control
behaviour. This module provides the chosen `BaseExceptionSignals` lowering
and the rejected `ExceptionSignals` and `ContinueLowering` adapters consumed
by `tests/test_contract_control.py`; each satisfies the
`ports.UnwindSemantics` shape by returning a `control_model.Trace` for
comparison with `control_model.UnwindModel`.
"""

import contextlib
import typing as typ

from contract_ratification import control_model

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc


class NextSignal(BaseException):
    """Compiler-owned signal raised by lowered `next`."""


class ExitSignal(BaseException):
    """Compiler-owned signal raised by lowered `exit`."""


class _ExceptionNextError(Exception):
    """Rejected `next` signal deriving from `Exception`."""


class _ExceptionExitError(Exception):
    """Rejected `exit` signal deriving from `Exception`."""


def _line(kind: control_model.JumpKind, lowering: tuple[str, str]) -> str:
    """Return the rendered statement for one jump kind.

    Returns
    -------
    str
    """
    if kind is control_model.JumpKind.NEXT:
        return lowering[0]
    if kind is control_model.JumpKind.EXIT:
        return lowering[1]
    return "break" if kind is control_model.JumpKind.BREAK else "continue"


@contextlib.contextmanager
def _recorder(
    events: list[control_model.TraceEntry], label: str
) -> cabc.Generator[None]:
    """Append an exit label when leaving a context, propagating exceptions.

    Yields
    ------
    None
    """
    try:
        yield None
    finally:
        events.append(label)


def _lines(
    shape: control_model.Shape,
    path: str,
    pad: str,
    lowering: tuple[str, str],
) -> list[str]:
    """Render one shape node as source lines.

    Returns
    -------
    list[str]
    """
    match shape:
        case control_model.Jump(kind=kind):
            return [pad + _line(kind, lowering)]
        case control_model.Pass():
            return [pad + "pass"]
        case _:
            return _compound_lines(
                typ.cast("control_model.Compound", shape), path, pad, lowering
            )


def _compound_lines(
    shape: control_model.Compound,
    path: str,
    pad: str,
    lowering: tuple[str, str],
) -> list[str]:
    """Render a loop, `try`, `with`, or `if` node as source lines.

    Returns
    -------
    list[str]
    """
    child = pad + "    "
    match shape:
        case control_model.For(body=body):
            lines = [
                f"{pad}for _ in range({control_model.LOOP_ITERATIONS}):",
                *_lines(body, f"{path}.b", child, lowering),
            ]
        case control_model.While(body=body):
            counter = "_i" + path.replace(".", "_")
            lines = [
                f"{pad}{counter} = 0",
                f"{pad}while {counter} < {control_model.LOOP_ITERATIONS}:",
                f"{pad}    {counter} += 1",
                *_lines(body, f"{path}.b", child, lowering),
            ]
        case control_model.TryFinally(body=body, final=final):
            lines = [
                f"{pad}try:",
                *_lines(body, f"{path}.b", child, lowering),
                f"{pad}finally:",
                f'{pad}    events.append("finally:{path}")',
                *_lines(final, f"{path}.f", child, lowering),
            ]
        case control_model.TryExceptException(body=body, raises=raises):
            lines = _try_except_lines(body, path, pad, (lowering, raises))
        case control_model.With(body=body):
            lines = [
                f'{pad}with _recorder(events, "exit:{path}"):',
                *_lines(body, f"{path}.b", child, lowering),
            ]
        case control_model.IfRecord(record=wanted, body=body):
            lines = [
                f"{pad}if NR == {wanted}:",
                *_lines(body, f"{path}.b", child, lowering),
            ]
    return lines


def _try_except_lines(
    body: control_model.Shape,
    path: str,
    pad: str,
    spec: tuple[tuple[str, str], bool],
) -> list[str]:
    """Render a `try`/`except Exception` around a rendered body.

    Returns
    -------
    list[str]
    """
    lowering, raises = spec
    child = pad + "    "
    body_lines = _lines(body, f"{path}.b", child, lowering)
    inner = [f'{child}raise Exception("shape")'] if raises else body_lines
    handler = body_lines if raises else [f"{child}pass"]
    return [f"{pad}try:", *inner, f"{pad}except Exception:", *handler]


class _Adapter:
    """Shared tracing adapter parameterized by lowering."""

    next_cls: type[BaseException] = NextSignal
    exit_cls: type[BaseException] = ExitSignal
    lowering: tuple[str, str] = ("raise _Next()", "raise _Exit()")
    wrap: bool = True

    def trace(
        self, shape: control_model.Shape, records: tuple[int, ...]
    ) -> control_model.Trace:
        """Trace the shape by running rendered Python.

        Returns
        -------
        control_model.Trace
        """
        pad = " " * (8 if self.wrap else 4)
        lines = [f"for NR in {list(records)!r}:", '    events.append(f"rule1:{NR}")']
        body = _lines(shape, "0", pad, self.lowering)
        if self.wrap:
            lines += [
                "    try:",
                *body,
                "    except _Next:",
                "        continue",
                "    except _Exit:",
                "        break",
            ]
        else:
            lines += body
        lines.append('    events.append(f"rule2:{NR}")')
        events: list[control_model.TraceEntry] = []
        namespace: dict[str, object] = {
            "events": events,
            "_Next": self.next_cls,
            "_Exit": self.exit_cls,
            "_recorder": _recorder,
        }
        try:
            exec(compile("\n".join(lines), "<shape>", "exec"), namespace)  # ruff: ignore[exec] - the host sketch executes rendered Python.
        except BaseException as error:  # ruff: ignore[catch-exception-or-base-exception] - the driver boundary records anything that escapes.
            events.append(("escaped", type(error).__name__))
        return tuple(events)


class BaseExceptionSignals(_Adapter):
    """Chosen lowering: signals derive from `BaseException`."""


class ExceptionSignals(_Adapter):
    """Rejected lowering: signals derive from `Exception`."""

    next_cls = _ExceptionNextError
    exit_cls = _ExceptionExitError


class ContinueLowering(_Adapter):
    """Rejected lowering: `next` and `exit` become loop control."""

    lowering = ("continue", "break")
    wrap = False
