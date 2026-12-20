"""Load `register.toml` documents into register domain values.

The loader is strict, like `job_corpus.adapters.toml_jobs`: unknown keys and
wrong-typed values fail with the register-relative path and dotted key. It
reuses the existing private TOML coercion helpers in place.
"""

import dataclasses
import tomllib
import typing as typ

from job_corpus.adapters.toml_values import (
    _all_required,
    _corpus_path,
    _dotted,
    _fail,
    _integer,
    _member,
    _no_unknown_keys,
    _required,
    _strings,
    _table,
    _tables,
    _text,
)
from job_corpus.ports import EvidenceFormatError

from contract_ratification import model

if typ.TYPE_CHECKING:  # pragma: no cover - type-checking imports only.
    import pathlib

    from job_corpus.adapters.toml_values import Where

SCHEMA_VERSION = 1
"""The only register schema version this loader accepts."""

_TOP_KEYS = frozenset({"schema", "verdicts", "decisions", "counterexamples", "probes"})
_VERDICT_KEYS = frozenset({
    "area",
    "owner_verdict",
    "decided_on",
    "decided_in",
    "exceptions",
})
_DECISION_KEYS = frozenset({
    "id",
    "area",
    "rule",
    "disposition",
    "proposal",
    "documents",
    "counterexamples",
    "evidence",
    "discharged_by",
})
_COUNTEREXAMPLE_KEYS = frozenset({"id", "area", "summary", "effect", "evidence"})
_PROBE_KEYS = frozenset({
    "id",
    "role",
    "script",
    "args",
    "stdin",
    "expected",
    "pairs_with",
    "platform",
    "skip_reason",
})
_EXPECTED_KEYS = frozenset({
    "stdout",
    "stdout_prefix",
    "stderr",
    "stderr_prefix",
    "stdout_count_below",
    "exit_status",
})


@dataclasses.dataclass(frozen=True, slots=True)
class _ExpectedOutcome:
    """Validated expected outcome fields for one probe declaration."""

    expected_stdout: str
    expected_stdout_prefix: bool
    expected_stdout_count_below: int | None
    expected_stderr: str | None
    expected_stderr_prefix: bool
    expected_status: int


def _load_verdict(value: object, where: Where) -> model.AreaVerdict:
    """Load one area verdict.

    Returns
    -------
    model.AreaVerdict
    """
    table = _table(value, where)
    _no_unknown_keys(table, _VERDICT_KEYS, where)
    _all_required(table, ("area", "owner_verdict"), where)
    return model.AreaVerdict(
        area=_member(model.ContractArea, table["area"], _dotted(where, "area")),
        owner_verdict=_member(
            model.OwnerVerdict,
            table["owner_verdict"],
            _dotted(where, "owner_verdict"),
        ),
        decided_on=_text(table.get("decided_on", ""), _dotted(where, "decided_on")),
        decided_in=_text(table.get("decided_in", ""), _dotted(where, "decided_in")),
        exceptions=_strings(table.get("exceptions", []), _dotted(where, "exceptions")),
    )


def _load_decision(value: object, where: Where) -> model.Decision:
    """Load one decision.

    Returns
    -------
    model.Decision
    """
    table = _table(value, where)
    _no_unknown_keys(table, _DECISION_KEYS, where)
    _all_required(
        table,
        (
            "id",
            "area",
            "rule",
            "disposition",
            "proposal",
            "documents",
            "counterexamples",
            "evidence",
            "discharged_by",
        ),
        where,
    )
    return model.Decision(
        id=_text(table["id"], _dotted(where, "id")),
        area=_member(model.ContractArea, table["area"], _dotted(where, "area")),
        rule=_text(table["rule"], _dotted(where, "rule")),
        disposition=_member(
            model.Disposition, table["disposition"], _dotted(where, "disposition")
        ),
        proposal=_text(table["proposal"], _dotted(where, "proposal")),
        documents=_strings(table["documents"], _dotted(where, "documents")),
        counterexamples=_strings(
            table["counterexamples"], _dotted(where, "counterexamples")
        ),
        evidence=_strings(table["evidence"], _dotted(where, "evidence")),
        discharged_by=_strings(table["discharged_by"], _dotted(where, "discharged_by")),
    )


def _load_counterexample(value: object, where: Where) -> model.Counterexample:
    """Load one counterexample.

    Returns
    -------
    model.Counterexample
    """
    table = _table(value, where)
    _no_unknown_keys(table, _COUNTEREXAMPLE_KEYS, where)
    _all_required(table, ("id", "area", "summary", "effect", "evidence"), where)
    return model.Counterexample(
        id=_text(table["id"], _dotted(where, "id")),
        area=_member(model.ContractArea, table["area"], _dotted(where, "area")),
        summary=_text(table["summary"], _dotted(where, "summary")),
        effect=_member(model.Effect, table["effect"], _dotted(where, "effect")),
        evidence=_strings(table["evidence"], _dotted(where, "evidence")),
    )


def _load_count_below(
    table: dict[str, object], where: Where, *, prefix: bool
) -> int | None:
    """Return the optional stdout count bound, validating its prefix use.

    Returns
    -------
    int | None
    """
    if "stdout_count_below" not in table:
        return None
    count_where = _dotted(where, "stdout_count_below")
    count_below = _integer(table["stdout_count_below"], count_where)
    if count_below <= 0:
        _fail(count_where, "expected a positive integer")
    if not prefix:
        _fail(count_where, "requires stdout_prefix = true")
    return count_below


def _load_expected(value: object, where: Where) -> _ExpectedOutcome:
    """Load and validate a probe's expected observable outcome.

    Returns
    -------
    _ExpectedOutcome
    """
    table = _table(value, where)
    _no_unknown_keys(table, _EXPECTED_KEYS, where)
    _all_required(table, ("stdout", "stdout_prefix", "exit_status"), where)
    prefix = table["stdout_prefix"]
    if not isinstance(prefix, bool):
        _fail(_dotted(where, "stdout_prefix"), "expected a boolean")
    stderr_prefix = table.get("stderr_prefix", False)
    if not isinstance(stderr_prefix, bool):
        _fail(_dotted(where, "stderr_prefix"), "expected a boolean")
    count_below = _load_count_below(table, where, prefix=prefix)
    stderr = (
        _text(table["stderr"], _dotted(where, "stderr")) if "stderr" in table else None
    )
    return _ExpectedOutcome(
        expected_stdout=_text(table["stdout"], _dotted(where, "stdout")),
        expected_stdout_prefix=prefix,
        expected_stdout_count_below=count_below,
        expected_stderr=stderr,
        expected_stderr_prefix=stderr_prefix,
        expected_status=_integer(table["exit_status"], _dotted(where, "exit_status")),
    )


def _load_platform(
    table: dict[str, object], where: Where
) -> tuple[model.PlatformRequirement, str]:
    """Load a probe's platform requirement and non-POSIX skip reason.

    Returns
    -------
    tuple[model.PlatformRequirement, str]
    """
    platform = _member(
        model.PlatformRequirement,
        table.get("platform", "any"),
        _dotted(where, "platform"),
    )
    skip_reason = _text(table.get("skip_reason", ""), _dotted(where, "skip_reason"))
    if platform is model.PlatformRequirement.POSIX and not skip_reason:
        _fail(
            _dotted(where, "skip_reason"),
            "a POSIX probe needs a stated non-POSIX skip reason",
        )
    if platform is model.PlatformRequirement.ANY and skip_reason:
        _fail(
            _dotted(where, "skip_reason"),
            "only a POSIX probe declares a non-POSIX skip reason",
        )
    return platform, skip_reason


def _load_probe(value: object, where: Where) -> model.Probe:
    """Load one declared probe and its expected observable outcome.

    Returns
    -------
    model.Probe
    """
    table = _table(value, where)
    _no_unknown_keys(table, _PROBE_KEYS, where)
    _all_required(table, ("id", "role", "script", "args", "stdin", "expected"), where)
    expected = _load_expected(
        _required(table, "expected", where), _dotted(where, "expected")
    )
    platform, skip_reason = _load_platform(table, where)
    return model.Probe(
        id=_text(table["id"], _dotted(where, "id")),
        role=_member(model.ProbeRole, table["role"], _dotted(where, "role")),
        script=str(
            _corpus_path(
                _text(table["script"], _dotted(where, "script")),
                where,
                key="script",
            )
        ),
        args=_strings(table["args"], _dotted(where, "args")),
        stdin=_text(table["stdin"], _dotted(where, "stdin")),
        expected_stdout=expected.expected_stdout,
        expected_stdout_prefix=expected.expected_stdout_prefix,
        expected_status=expected.expected_status,
        pairs_with=_text(table.get("pairs_with", ""), _dotted(where, "pairs_with")),
        expected_stderr=expected.expected_stderr,
        expected_stderr_prefix=expected.expected_stderr_prefix,
        expected_stdout_count_below=expected.expected_stdout_count_below,
        platform=platform,
        skip_reason=skip_reason,
    )


def load_register(
    document_text: str, relative: pathlib.PurePosixPath
) -> model.Register:
    """Load one register document.

    Parameters
    ----------
    document_text : str
        The decoded TOML text.
    relative : pathlib.PurePosixPath
        The register's path relative to the repository root.

    Returns
    -------
    model.Register

    Raises
    ------
    EvidenceFormatError
        If the schema version is wrong, TOML is invalid, a key is unknown, or
        a value has the wrong type.
    """
    try:
        document = tomllib.loads(document_text)
    except tomllib.TOMLDecodeError as error:
        message = f"invalid TOML: {error}"
        raise EvidenceFormatError(message, path=relative, key="") from error
    where: Where = (relative, "")
    table = _table(document, where)
    _no_unknown_keys(table, _TOP_KEYS, where)
    _all_required(
        table, ("schema", "verdicts", "decisions", "counterexamples", "probes"), where
    )
    schema = _integer(table["schema"], _dotted(where, "schema"))
    if schema != SCHEMA_VERSION:
        _fail(_dotted(where, "schema"), f"expected {SCHEMA_VERSION}, got {schema!r}")
    return model.Register(
        verdicts=tuple(
            _load_verdict(item, _dotted(where, "verdicts"))
            for item in _tables(table["verdicts"], _dotted(where, "verdicts"))
        ),
        decisions=tuple(
            _load_decision(item, _dotted(where, "decisions"))
            for item in _tables(table["decisions"], _dotted(where, "decisions"))
        ),
        counterexamples=tuple(
            _load_counterexample(item, _dotted(where, "counterexamples"))
            for item in _tables(
                table["counterexamples"], _dotted(where, "counterexamples")
            )
        ),
        probes=tuple(
            _load_probe(item, _dotted(where, "probes"))
            for item in _tables(table["probes"], _dotted(where, "probes"))
        ),
    )


def load_register_file(
    path: pathlib.Path, relative: pathlib.PurePosixPath
) -> model.Register:
    """Read and load one register file.

    Parameters
    ----------
    path : pathlib.Path
        The register file to read.
    relative : pathlib.PurePosixPath
        The register's path relative to the repository root.

    Returns
    -------
    model.Register

    Raises
    ------
    EvidenceFormatError
        If the file cannot be read or decoded.
    """
    try:
        text = path.read_text(encoding="utf-8", newline="")
    except (OSError, UnicodeDecodeError) as error:
        message = f"cannot read register file: {error}"
        raise EvidenceFormatError(message, path=relative, key="") from error
    return load_register(text, relative)
