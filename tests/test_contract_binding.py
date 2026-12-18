"""Host evidence for binding visibility (INV-BIND-1 and CX-34).

Exercises the binding-visibility ports through the host sketches in
`contract_ratification.adapters.host_binding`. Generated binding cases compare
the accepted commit-after-guard path with native `match` and tentative-commit
alternatives; examples cover guard helpers, comparison operators, and lazy
scopes.
"""

import typing as typ

import hypothesis as hyp
import pytest
from contract_ratification import ports
from contract_ratification.adapters import host_binding
from hypothesis import strategies as st

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import collections.abc as cabc

NAMES = ("port", "limit", "a", "b")
"""The capture and global names available to generated cases."""

_DEFINED = ("port", "limit")
"""Prior-namespace names every generated case may reference."""


def _merge_prior(
    base: cabc.Mapping[str, object], extra: cabc.Mapping[str, int]
) -> dict[str, object]:
    """Merge a base prior namespace with optional extra globals.

    Returns
    -------
    dict[str, object]
    """
    return {**base, **extra}


def _values() -> st.SearchStrategy[int]:
    """Return small integer values for prior and subject entries.

    Returns
    -------
    st.SearchStrategy[int]
    """
    return st.integers(0, 2)


PRIOR = st.tuples(
    st.fixed_dictionaries({name: _values() for name in _DEFINED}),
    st.dictionaries(st.sampled_from(("a", "b")), _values(), max_size=2),
).map(lambda pair: _merge_prior(*pair))
SUBJECTS = st.lists(_values(), min_size=0, max_size=3).map(tuple)


def _case_for_names(names: tuple[str, ...]) -> st.SearchStrategy[ports.BindingCase]:
    """Return a strategy for cases with the given capture names.

    Returns
    -------
    st.SearchStrategy[ports.BindingCase]
    """
    universe = tuple(dict.fromkeys((*names, *_DEFINED)))
    comparisons = st.builds(
        ports.BindingCase,
        names=st.just(names),
        guard=st.builds(
            ports.BindingCompare,
            left=st.sampled_from(universe),
            operator=st.sampled_from(("==", "!=", "<", ">")),
            right=st.sampled_from(universe),
        ),
    )
    choices = [
        st.just(ports.BindingCase(names, ports.BindingConst(value=False))),
        st.just(ports.BindingCase(names, ports.BindingConst(value=True))),
        comparisons,
    ]
    if names:
        choices.append(
            st.builds(
                ports.BindingCase,
                names=st.just(names),
                guard=st.builds(ports.BindingHelper, name=st.sampled_from(names)),
            )
        )
    return st.one_of(*choices)


_CASE = (
    st
    .lists(st.sampled_from(NAMES), min_size=0, max_size=3, unique=True)
    .map(tuple)
    .flatmap(_case_for_names)
)
_HELPER_CASE = st.builds(
    ports.BindingCase,
    names=st.just(("port",)),
    guard=st.just(ports.BindingHelper("port")),
)
CASES = st.one_of(
    st.lists(_CASE, min_size=0, max_size=3),
    st.lists(_HELPER_CASE, min_size=1, max_size=3),
)


def _resolve(
    name: str, candidates: dict[str, object], prior: dict[str, object]
) -> object:
    """Resolve a guard name from candidates first, then prior globals.

    Returns
    -------
    object
    """
    return candidates[name] if name in candidates else prior[name]


def _compare(left: object, operator: str, right: object) -> bool:
    """Evaluate one comparison over resolved guard operands.

    Returns
    -------
    bool

    Raises
    ------
    AssertionError
        If the operator is unknown.
    """
    if operator == "==":
        return left == right
    if operator == "!=":
        return left != right
    if operator == "<":
        return typ.cast("int", left) < typ.cast("int", right)
    if operator == ">":
        return typ.cast("int", left) > typ.cast("int", right)
    message = f"unknown operator: {operator}"
    raise AssertionError(message)


def _guard_holds(
    guard: ports.BindingGuard,
    candidates: dict[str, object],
    prior: dict[str, object],
) -> bool:
    """Evaluate a guard with candidates as locals and prior as globals.

    Returns
    -------
    bool

    Raises
    ------
    AssertionError
        If the guard variant is unknown.
    """
    match guard:
        case ports.BindingConst(value=value):
            return value
        case ports.BindingCompare(left=left, operator=operator, right=right):
            return _compare(
                _resolve(left, candidates, prior),
                operator,
                _resolve(right, candidates, prior),
            )
        case ports.BindingHelper(name=name):
            return candidates[name] != prior["port"]
    message = f"unknown guard: {guard!r}"
    raise AssertionError(message)


def _expected_namespace(
    prior: dict[str, object],
    subject: tuple[object, ...],
    cases: tuple[ports.BindingCase, ...],
) -> dict[str, object]:
    """Compute the reference namespace directly from the case list.

    Returns
    -------
    dict[str, object]
    """
    namespace = dict(prior)
    for case in cases:
        if len(case.names) != len(subject):
            continue
        candidates = dict(zip(case.names, subject, strict=True))
        if _guard_holds(case.guard, candidates, prior):
            namespace.update(candidates)
            break
    return namespace


def _check(
    adapter: ports.BindingSemantics,
    prior: dict[str, object],
    subject: tuple[object, ...],
    cases: tuple[ports.BindingCase, ...],
) -> None:
    """Assert an adapter's namespace matches the reference model."""
    expected = _expected_namespace(prior, subject, cases)
    actual = adapter.namespace_after(prior, subject, cases)
    why = (
        f"prior={prior!r} subject={subject!r} cases={cases!r} "
        f"expected={expected!r} actual={actual!r}"
    )
    assert actual == expected, why


@hyp.given(prior=PRIOR, subject=SUBJECTS, cases=CASES)
@hyp.example(
    prior={"port": 1, "limit": 2},
    subject=(1, 1),
    cases=(
        ports.BindingCase(("port", "a"), ports.BindingConst(value=False)),
        ports.BindingCase(("a", "port"), ports.BindingCompare("a", "==", "port")),
    ),
)
@hyp.example(
    prior={"port": 0, "limit": 5},
    subject=(1,),
    cases=(ports.BindingCase(("a",), ports.BindingConst(value=False)),),
)
@hyp.example(
    prior={"port": 0, "limit": 5},
    subject=(1,),
    cases=(
        ports.BindingCase(("a", "b"), ports.BindingConst(value=True)),
        ports.BindingCase(("a",), ports.BindingConst(value=True)),
    ),
)
@hyp.example(
    prior={"port": 80, "limit": 0},
    subject=(443,),
    cases=(ports.BindingCase(("port",), ports.BindingHelper("port")),),
)
def test_binding_transaction_preserves_prior_state(
    prior: dict[str, object],
    subject: tuple[object, ...],
    cases: tuple[ports.BindingCase, ...],
) -> None:
    """The chosen adapter commits only the first accepted case's bindings."""
    _check(host_binding.CommitAfterGuard(), prior, subject, cases)


def test_compare_orders_integers_and_rejects_unknown_operators() -> None:
    """Ordering comparisons read integers, and an unknown operator is a bug."""
    assert _compare(1, "<", 2), "one is less than two"
    assert not _compare(2, "<", 1), "two is not less than one"
    assert _compare(2, ">", 1), "two is greater than one"
    assert not _compare(1, ">", 2), "one is not greater than two"
    with pytest.raises(AssertionError, match="unknown operator"):
        _compare(1, "~", 1)
    guard = typ.cast("ports.BindingGuard", object())
    with pytest.raises(AssertionError, match="unknown guard"):
        _guard_holds(guard, {}, {"port": 0})


def test_guard_expression_rejects_an_unknown_variant() -> None:
    """An unsupported guard variant cannot be rendered as Python source."""
    guard = typ.cast("ports.BindingGuard", object())
    with pytest.raises(TypeError, match="unsupported guard"):
        host_binding._guard_expr(guard)


def _failing_cases(
    adapter: ports.BindingSemantics,
) -> tuple[ports.BindingCase, ...]:
    """Run the binding property against an adapter and return the shrunk cases.

    Returns
    -------
    tuple[ports.BindingCase, ...]
        The shrunk falsifying case list.
    """
    seen: list[tuple[ports.BindingCase, ...]] = []

    @hyp.settings(database=None, report_multiple_bugs=False, derandomize=True)
    @hyp.given(prior=PRIOR, subject=SUBJECTS, cases=CASES)
    def property_(
        prior: dict[str, object],
        subject: tuple[object, ...],
        cases: tuple[ports.BindingCase, ...],
    ) -> None:
        """Check one adapter against the reference model."""
        seen.append(cases)
        _check(adapter, prior, subject, cases)

    with pytest.raises(AssertionError):
        property_()
    return seen[-1]


def test_native_match_leaks_candidates() -> None:
    """Native match leaves a false-guard pattern's candidates bound."""
    shrunk = _failing_cases(host_binding.NativeMatch())
    why = f"the shrunk case list must contain a false guard: {shrunk!r}"
    assert any(case.guard == ports.BindingConst(value=False) for case in shrunk), why


def test_tentative_commit_changes_guard_helpers() -> None:
    """Tentative commit lets a guard helper see the candidate value."""
    shrunk = _failing_cases(host_binding.TentativeCommit())
    why = f"the shrunk case list must contain a helper call: {shrunk!r}"
    assert any(isinstance(case.guard, ports.BindingHelper) for case in shrunk), why


def test_guard_helper_sees_committed_state() -> None:
    """A helper called from a guard reads the committed global, not the candidate."""
    prior: dict[str, object] = {"port": 80, "limit": 0}
    case = ports.BindingCase(("port",), ports.BindingHelper("port"))
    accepted = host_binding.CommitAfterGuard().namespace_after(prior, (443,), (case,))
    rejected = host_binding.CommitAfterGuard().namespace_after(prior, (80,), (case,))
    tentative = host_binding.TentativeCommit().namespace_after(prior, (443,), (case,))
    why = "a helper must read committed program state, and tentative commit must not"
    assert accepted == {"port": 443, "limit": 0}, why
    assert rejected == prior, why
    assert tentative == prior, why


def test_guard_reads_record_scoped_names() -> None:
    """Guards may read current-record globals, including regex MATCH."""
    prior: dict[str, object] = {
        "port": 0,
        "limit": 0,
        "NR": 2,
        "MATCH": "svc=a",
    }
    adapter = host_binding.CommitAfterGuard()
    match_case = ports.BindingCase(
        ("name",), ports.BindingCompare("name", "==", "MATCH")
    )
    number_case = ports.BindingCase(
        ("record",), ports.BindingCompare("record", "==", "NR")
    )
    matched = adapter.namespace_after(prior, ("svc=a",), (match_case,))
    numbered = adapter.namespace_after(prior, (2,), (number_case,))
    missed = adapter.namespace_after(prior, ("svc=b",), (match_case,))
    why = "guards must read record-scoped names, and reject other records"
    assert matched == prior | {"name": "svc=a"}, why
    assert numbered == prior | {"record": 2}, why
    assert missed == prior, why


def lazy_scope_reads_later_record() -> tuple[object, ...]:
    """Show that lazy scopes read the later record while defaults stay eager.

    Returns
    -------
    tuple[object, ...]
    """
    source = (
        "NR = 1\n"
        "gen = (NR for _ in (0,))\n"
        "def f(x=NR):\n"
        "    return x\n"
        "lam = lambda x=NR: x\n"
        "def annotated(x: NR):\n"
        "    return x\n"
        "type Alias = list[NR]\n"
        "NR = 2\n"
        "result = (next(gen), f(), lam(), annotated.__annotations__['x'], "
        "Alias.__value__)\n"
    )
    namespace: dict[str, object] = {}
    exec(compile(source, "<lazy>", "exec"), namespace)  # ruff: ignore[exec-builtin] - runs the lazy-scope experiment.
    return typ.cast("tuple[object, ...]", namespace["result"])


def test_lazy_scopes_read_later_record() -> None:
    """Generators, lambdas, annotations and type aliases read the later record."""
    observed = lazy_scope_reads_later_record()
    expected = (2, 1, 1, 2, list.__class_getitem__(2))
    why = f"eager defaults keep 1 while lazy scopes read 2, got {observed!r}"
    assert observed == expected, why
