"""Load ``job.toml`` documents into corpus domain values.

A job file is evidence, so the loader is strict: an unknown key, a missing
table, or an unrecognized enum member fails with the job file and TOML key
rather than defaulting. This schema walk reads tables in order and delegates
scalars to `toml_values`, which owns ``text``/``hex``, ``where`` and `_fail`.
"""

import pathlib
import typing as typ

from job_corpus import model
from job_corpus.adapters import toml_values
from job_corpus.adapters.toml_source import reject_multiline_text_carriage_returns
from job_corpus.ports import EvidenceFormatError

if typ.TYPE_CHECKING:
    from job_corpus.adapters.toml_values import Where

SCHEMA_VERSION = 1
"""The only ``job.toml`` schema version this loader accepts."""

_REQUIRED_JOB_KEYS = (
    "id",
    "title",
    "category",
    "goals",
    "decisions",
    "contracts",
    "evidence_status",
    "provenance",
    "program",
    "alternatives",
    "cases",
)
_JOB_KEYS = frozenset({"schema", "observations", *_REQUIRED_JOB_KEYS})
_PROGRAM_KEYS = frozenset({"path", "args"})
_SCRIPT_KEYS = frozenset({"kind", "path", "args", "comparison", "divergences"})
_DESCRIBED_KEYS = frozenset({"kind", "tool", "description"})
_DIVERGENCE_KEYS = frozenset({"case", "reason", "stdout", "hex", "exit_status"})
_CASE_KEYS = frozenset({
    "id",
    "tags",
    "operands",
    "inputs",
    "expected",
    "earliest_task",
})
_INPUT_KEYS = frozenset({"name", "text", "hex"})
_EXPECTED_KEYS = frozenset({"stdout", "exit_status", "failure"})
_OBSERVATION_KEYS = frozenset({"id", "kind", "contracts", "questions", "summary"})
_REQUIRED_CASE_KEYS = ("id", "operands", "inputs", "expected", "earliest_task")
_REQUIRED_SCRIPT_KEYS = ("kind", "path")
_REQUIRED_DESCRIBED_KEYS = ("kind", "description")
_REQUIRED_INPUT_KEYS = ("name",)
_REQUIRED_EXPECTED_KEYS = ("stdout", "exit_status", "failure")
_REQUIRED_OBSERVATION_KEYS = ("id", "kind", "summary")


def _load_input(value: object, where: Where) -> model.InputFile:
    """Load one named input file, with its operand name and exact bytes.

    Returns
    -------
    model.InputFile
    """
    table = toml_values._shaped_table(value, _INPUT_KEYS, _REQUIRED_INPUT_KEYS, where)
    return model.InputFile(
        name=toml_values._text(table["name"], toml_values._dotted(where, "name")),
        content=toml_values._contents(table, where),
    )


def _load_expected(value: object, where: Where) -> model.ExpectedOutcome:
    """Load a case's expected standard output, exit status, and failure category.

    Returns
    -------
    model.ExpectedOutcome
    """
    table = toml_values._shaped_table(
        value, _EXPECTED_KEYS, _REQUIRED_EXPECTED_KEYS, where
    )
    return model.ExpectedOutcome(
        stdout=toml_values._text(
            table["stdout"], toml_values._dotted(where, "stdout")
        ).encode("utf-8"),
        exit_status=toml_values._integer(
            table["exit_status"], toml_values._dotted(where, "exit_status")
        ),
        failure=toml_values._member(
            model.Failure, table["failure"], toml_values._dotted(where, "failure")
        ),
    )


def _load_case(value: object, where: Where) -> model.JobCase:
    """Load one case: operands, inputs, expected outcome, and earliest task.

    Returns
    -------
    model.JobCase
    """
    table = toml_values._shaped_table(value, _CASE_KEYS, _REQUIRED_CASE_KEYS, where)
    return model.JobCase(
        case_id=toml_values._text(table["id"], toml_values._dotted(where, "id")),
        tags=toml_values._members(
            model.CaseTag, table.get("tags", []), toml_values._dotted(where, "tags")
        ),
        operands=toml_values._strings(
            table["operands"], toml_values._dotted(where, "operands")
        ),
        inputs=tuple(
            _load_input(item, toml_values._dotted(where, "inputs"))
            for item in toml_values._tables(
                table["inputs"], toml_values._dotted(where, "inputs")
            )
        ),
        expected=_load_expected(
            table["expected"], toml_values._dotted(where, "expected")
        ),
        earliest_task=toml_values._text(
            table["earliest_task"], toml_values._dotted(where, "earliest_task")
        ),
    )


def _load_path_and_args(
    table: dict[str, object], where: Where
) -> tuple[pathlib.PurePosixPath, tuple[str, ...]]:
    """Load a corpus-relative path and optional arguments from one table.

    Returns
    -------
    tuple[pathlib.PurePosixPath, tuple[str, ...]]
    """
    path = toml_values._corpus_path(
        toml_values._text(table["path"], toml_values._dotted(where, "path")), where
    )
    args = toml_values._strings(
        table.get("args", []), toml_values._dotted(where, "args")
    )
    return path, args


def _load_program(value: object, where: Where) -> model.ProposedProgram:
    """Load the proposed, non-executable pokie program.

    Returns
    -------
    model.ProposedProgram
        Its corpus-relative path, resolved against ``where``'s file, and args.
    """
    table = toml_values._shaped_table(value, _PROGRAM_KEYS, ("path",), where)
    return model.ProposedProgram(*_load_path_and_args(table, where))


def _load_divergence(value: object, where: Where) -> model.Divergence:
    """Load one declared divergence: the case, why, and expected outcome.

    Returns
    -------
    model.Divergence
    """
    table = toml_values._shaped_table(
        value, _DIVERGENCE_KEYS, ("case", "reason", "exit_status"), where
    )
    return model.Divergence(
        case_id=toml_values._text(table["case"], toml_values._dotted(where, "case")),
        reason=toml_values._text(table["reason"], toml_values._dotted(where, "reason")),
        stdout=toml_values._contents(table, where, names=("stdout", "hex")),
        exit_status=toml_values._integer(
            table["exit_status"], toml_values._dotted(where, "exit_status")
        ),
    )


def _load_script(
    table: dict[str, object], kind: model.ScriptKind, where: Where
) -> model.ScriptImplementation:
    """Load an executable alternative from its already-read ``table``.

    Returns
    -------
    model.ScriptImplementation
    """
    table = toml_values._shaped_table(table, _SCRIPT_KEYS, _REQUIRED_SCRIPT_KEYS, where)
    path, args = _load_path_and_args(table, where)
    return model.ScriptImplementation(
        kind=kind,
        path=path,
        args=args,
        comparison=toml_values._member(
            model.Comparison,
            table.get("comparison", model.Comparison.EXACT.value),
            toml_values._dotted(where, "comparison"),
        ),
        divergences=tuple(
            _load_divergence(item, toml_values._dotted(where, "divergences"))
            for item in toml_values._tables(
                table.get("divergences", []), toml_values._dotted(where, "divergences")
            )
        ),
    )


def _load_described(
    table: dict[str, object], kind: model.DescribedKind, where: Where
) -> model.DescribedAlternative:
    """Load an alternative the corpus names but does not execute.

    An absent ``tool`` becomes the empty string of an unnamed status quo.

    Returns
    -------
    model.DescribedAlternative
    """
    table = toml_values._shaped_table(
        table, _DESCRIBED_KEYS, _REQUIRED_DESCRIBED_KEYS, where
    )
    return model.DescribedAlternative(
        kind=kind,
        tool=toml_values._text(
            table.get("tool", ""), toml_values._dotted(where, "tool")
        ),
        description=toml_values._text(
            table["description"], toml_values._dotted(where, "description")
        ),
    )


def _load_alternative(value: object, where: Where) -> model.Alternative:
    """Load one alternative, choosing its shape from its ``kind``.

    Returns
    -------
    model.Alternative
        A script for an executable language, else the described alternative.
    """
    table = toml_values._table(value, where)
    raw = toml_values._text(
        toml_values._required(table, "kind", where), toml_values._dotted(where, "kind")
    )
    by_name = {member.value: member for member in model.ScriptKind}
    described = {member.value: member for member in model.DescribedKind}
    if raw in by_name:
        return _load_script(table, by_name[raw], where)
    if raw in described:
        return _load_described(table, described[raw], where)
    known = ", ".join(repr(name) for name in (*by_name, *described))
    return toml_values._fail(
        toml_values._dotted(where, "kind"), f"expected one of {known}; got {raw!r}"
    )


def _load_observation(value: object, where: Where) -> model.Observation:
    """Load one recorded contract tension.

    Returns
    -------
    model.Observation
        The tension, with absent ``contracts`` and ``questions`` empty.
    """
    table = toml_values._shaped_table(
        value, _OBSERVATION_KEYS, _REQUIRED_OBSERVATION_KEYS, where
    )
    return model.Observation(
        observation_id=toml_values._text(table["id"], toml_values._dotted(where, "id")),
        kind=toml_values._member(
            model.ObservationKind, table["kind"], toml_values._dotted(where, "kind")
        ),
        contracts=toml_values._strings(
            table.get("contracts", []), toml_values._dotted(where, "contracts")
        ),
        questions=toml_values._members(
            model.QuestionId,
            table.get("questions", []),
            toml_values._dotted(where, "questions"),
        ),
        summary=toml_values._text(
            table["summary"], toml_values._dotted(where, "summary")
        ),
    )


def _load_identity(
    table: dict[str, object], relative: pathlib.PurePosixPath, where: Where
) -> str:
    """Check the schema and that ``id`` names the containing directory.

    Returns
    -------
    str
    """
    schema_where = toml_values._dotted(where, "schema")
    schema = toml_values._integer(
        toml_values._required(table, "schema", where), schema_where
    )
    if schema != SCHEMA_VERSION:
        toml_values._fail(schema_where, f"expected {SCHEMA_VERSION}, got {schema!r}")
    toml_values._all_required(table, _REQUIRED_JOB_KEYS, where)
    directory = relative.parent.name
    document_id = toml_values._text(table["id"], (relative, "id"))
    if document_id != directory:
        toml_values._fail(
            (relative, "id"),
            f"expected {directory!r} to match the directory name; got {document_id!r}",
        )
    return document_id


def load_job(document_text: str, relative: pathlib.PurePosixPath) -> model.CorpusJob:
    """Load one job document, keyed by its corpus-relative path.

    Parameters
    ----------
    document_text : str
    relative : pathlib.PurePosixPath
        The file's path relative to the corpus root, which names its directory.

    Returns
    -------
    model.CorpusJob
    """
    reject_multiline_text_carriage_returns(document_text, relative)
    document = toml_values._parse_document(document_text, relative)
    where: Where = (relative, "")
    table = toml_values._shaped_table(document, _JOB_KEYS, (), where)
    document_id = _load_identity(table, relative, where)
    return model.CorpusJob(
        job_id=document_id,
        title=toml_values._text(table["title"], (relative, "title")),
        category=toml_values._member(
            model.JobCategory, table["category"], (relative, "category")
        ),
        goals=toml_values._strings(table["goals"], (relative, "goals")),
        decisions=toml_values._members(
            model.QuestionId, table["decisions"], (relative, "decisions")
        ),
        contracts=toml_values._strings(table["contracts"], (relative, "contracts")),
        evidence_status=toml_values._member(
            model.EvidenceStatus,
            table["evidence_status"],
            (relative, "evidence_status"),
        ),
        provenance=toml_values._strings(table["provenance"], (relative, "provenance")),
        program=_load_program(table["program"], (relative, "program")),
        alternatives=tuple(
            _load_alternative(item, (relative, "alternatives"))
            for item in toml_values._tables(
                table["alternatives"], (relative, "alternatives")
            )
        ),
        cases=tuple(
            _load_case(item, (relative, "cases"))
            for item in toml_values._tables(table["cases"], (relative, "cases"))
        ),
        observations=tuple(
            _load_observation(item, (relative, "observations"))
            for item in toml_values._tables(
                table.get("observations", []), (relative, "observations")
            )
        ),
    )


def load_jobs(corpus_root: pathlib.Path) -> tuple[model.CorpusJob, ...]:
    r"""Load every job in the corpus, ordered by directory name.

    Order keeps identifiers stable; ``newline=""`` preserves the ``\r`` that
    `toml_source` must see, which universal newlines would erase.

    Parameters
    ----------
    corpus_root : pathlib.Path
        The directory containing ``jobs/<job-id>/job.toml``.

    Returns
    -------
    tuple[model.CorpusJob, ...]
        Every loaded job; an empty corpus is a coverage gap, not an error.

    Raises
    ------
    EvidenceFormatError
        If a job file cannot be read.
    """
    loaded: list[model.CorpusJob] = []
    for document_path in sorted((corpus_root / "jobs").glob("*/job.toml")):
        relative = pathlib.PurePosixPath(
            document_path.relative_to(corpus_root).as_posix()
        )
        try:
            text = document_path.read_text(encoding="utf-8", newline="")
        except (OSError, UnicodeDecodeError) as error:
            message = f"cannot read job file: {error}"
            raise EvidenceFormatError(message, path=relative, key="") from error
        loaded.append(load_job(text, relative))
    return tuple(loaded)
